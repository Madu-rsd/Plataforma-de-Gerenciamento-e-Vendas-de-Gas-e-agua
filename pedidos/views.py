import re
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.formats import number_format
from django.views.decorators.http import require_POST

from produtos.models import Produto
from usuarios.permissoes import ADMINISTRADOR, CLIENTE, ENTREGADOR, perfil_requerido, tipo_usuario

from .models import (
    QUANTIDADE_MAXIMA_POR_ITEM,
    TROCO_MAXIMO,
    VALOR_MAXIMO_PEDIDO,
    ItemPedido,
    Pedido,
)

PADRAO_QUANTIDADE = re.compile(r'[0-9]{1,6}')
STATUS_ENCERRADOS = (Pedido.ENTREGUE, Pedido.CANCELADO)


def _pedidos_otimizados():
    """Consulta com os relacionamentos já carregados (evita N+1)."""
    itens = ItemPedido.objects.select_related('produto')
    return (
        Pedido.objects
        .select_related('cliente__perfil', 'entregador')
        .prefetch_related(Prefetch('itens', queryset=itens))
    )


def _anexar_acoes(pedidos, tipo):
    """Calcula, para cada pedido, as ações de status liberadas ao perfil atual."""
    lista = list(pedidos)
    for pedido in lista:
        pedido.acoes = pedido.transicoes_permitidas(tipo)
    return lista


def _ler_quantidade(bruto):
    """Converte a quantidade enviada; levanta ValueError se inválida."""
    bruto = (bruto or '').strip()
    if not bruto:
        return 0
    if not PADRAO_QUANTIDADE.fullmatch(bruto):
        raise ValueError('quantidade inválida')
    return int(bruto)


def _ler_troco(bruto):
    """Converte o troco; levanta ValueError (mensagem amigável) se inválido."""
    bruto = (bruto or '').replace(',', '.').strip()
    if not bruto:
        return None
    try:
        troco = Decimal(bruto)
    except InvalidOperation:
        raise ValueError('Valor de troco inválido.')
    if not troco.is_finite() or troco <= 0:
        raise ValueError('Valor de troco inválido.')
    if troco.as_tuple().exponent < -2:
        raise ValueError('O troco deve ter no máximo duas casas decimais.')
    if troco > TROCO_MAXIMO:
        raise ValueError('Valor de troco acima do permitido.')
    return troco


def _criar_pedido(request):
    erros = []
    endereco = (request.POST.get('endereco') or '').strip()
    pagamento = request.POST.get('forma_pagamento') or 'PIX'

    if not 5 <= len(endereco) <= 255:
        erros.append('Por favor, informe um endereço de entrega completo (entre 5 e 255 caracteres).')

    if pagamento not in dict(Pedido.PAGAMENTO_CHOICES):
        erros.append('Forma de pagamento inválida.')

    itens_validos = []
    total = Decimal('0.00')
    for produto in Produto.objects.filter(ativo=True):
        try:
            qtd = _ler_quantidade(request.POST.get(f'qtd_{produto.id}'))
        except ValueError:
            erros.append(f'Quantidade inválida para "{produto.nome}". Use apenas números inteiros.')
            continue
        if qtd == 0:
            continue
        if qtd > QUANTIDADE_MAXIMA_POR_ITEM:
            erros.append(
                f'A quantidade máxima por produto é {QUANTIDADE_MAXIMA_POR_ITEM} ("{produto.nome}").'
            )
            continue
        itens_validos.append((produto, qtd))
        total += produto.preco * qtd

    if not itens_validos and not erros:
        erros.append('Selecione pelo menos 1 produto para finalizar o pedido.')

    if total > VALOR_MAXIMO_PEDIDO:
        erros.append('O valor total do pedido excede o limite permitido.')

    troco = None
    if pagamento == 'DINHEIRO':
        try:
            troco = _ler_troco(request.POST.get('troco_para'))
        except ValueError as exc:
            erros.append(str(exc))
        else:
            if troco is not None and total and troco < total:
                erros.append('O valor para troco deve ser maior ou igual ao total do pedido.')

    if erros:
        for erro in erros:
            messages.error(request, erro)
        return redirect('pedidos')

    try:
        with transaction.atomic():
            pedido = Pedido(
                cliente=request.user,
                endereco_entrega=endereco,
                forma_pagamento=pagamento,
                troco_para=troco,
                valor_total=total,
            )
            pedido.full_clean()
            pedido.save()
            for produto, qtd in itens_validos:
                item = ItemPedido(
                    pedido=pedido,
                    produto=produto,
                    quantidade=qtd,
                    preco_unitario=produto.preco,
                )
                item.full_clean()
                item.save()
    except ValidationError as exc:
        messages.error(request, 'Não foi possível registrar o pedido: ' + ' '.join(exc.messages))
        return redirect('pedidos')

    messages.success(request, f'Pedido #{pedido.id} realizado com sucesso! Total: R$ {number_format(total, decimal_pos=2)}')
    return redirect('pedidos')


@login_required
def gerenciar_pedidos(request):
    tipo = tipo_usuario(request.user)

    if request.method == 'POST':
        if tipo != CLIENTE:
            raise PermissionDenied  # somente clientes realizam pedidos
        return _criar_pedido(request)

    contexto = {'tipo_usuario': tipo}

    if tipo == CLIENTE:
        pedidos = _pedidos_otimizados().filter(cliente=request.user).order_by('-criado_em')
        contexto.update({
            'produtos': Produto.objects.filter(ativo=True).order_by('id'),
            'pedidos': _anexar_acoes(pedidos, tipo),
            'quantidade_maxima': QUANTIDADE_MAXIMA_POR_ITEM,
        })

    elif tipo == ENTREGADOR:
        pedidos = _pedidos_otimizados().filter(entregador=request.user).order_by('-criado_em')
        pedidos = _anexar_acoes(pedidos, tipo)
        contexto.update({
            'em_andamento': [p for p in pedidos if p.status not in STATUS_ENCERRADOS],
            'concluidos': [p for p in pedidos if p.status in STATUS_ENCERRADOS],
        })

    else:  # administrador
        pedidos = _pedidos_otimizados().order_by('-criado_em')

        status = request.GET.get('status', '')
        if status in dict(Pedido.STATUS_CHOICES):
            pedidos = pedidos.filter(status=status)
        else:
            status = ''

        filtro_entregador = request.GET.get('entregador', '')
        if filtro_entregador == 'sem':
            pedidos = pedidos.filter(entregador__isnull=True)
        elif filtro_entregador.isascii() and filtro_entregador.isdigit():
            pedidos = pedidos.filter(entregador_id=int(filtro_entregador))
        else:
            filtro_entregador = ''

        entregadores = (
            User.objects.filter(is_active=True, perfil__tipo=ENTREGADOR)
            .annotate(em_aberto=Count(
                'entregas',
                filter=Q(entregas__status__in=[Pedido.PENDENTE, Pedido.EM_ROTA]),
            ))
            .order_by('first_name', 'username')
        )
        contexto.update({
            'pedidos': _anexar_acoes(pedidos, tipo),
            'entregadores': entregadores,
            'status_filtro': status,
            'entregador_filtro': filtro_entregador,
            'status_choices': Pedido.STATUS_CHOICES,
        })

    return render(request, 'pedidos/pedidos.html', contexto)


@require_POST
@perfil_requerido(ADMINISTRADOR, ENTREGADOR)
def atualizar_status_pedido(request, pk):
    tipo = tipo_usuario(request.user)

    if tipo == ADMINISTRADOR:
        pedido = get_object_or_404(Pedido, pk=pk)
    else:
        # Entregador só enxerga/altera pedidos atribuídos a ele.
        pedido = get_object_or_404(Pedido, pk=pk, entregador=request.user)

    novo_status = request.POST.get('status', '')
    permitidos = dict(pedido.transicoes_permitidas(tipo))

    if novo_status not in permitidos:
        messages.error(
            request,
            f'Não é possível alterar o Pedido #{pedido.id} de '
            f'"{pedido.get_status_display()}" para esse status.'
        )
        return redirect('pedidos')

    pedido.status = novo_status
    pedido.save(update_fields=['status'])
    messages.success(
        request,
        f'Status do Pedido #{pedido.id} atualizado para {pedido.get_status_display()}.'
    )
    return redirect('pedidos')


@require_POST
@perfil_requerido(ADMINISTRADOR)
def atribuir_entregador(request, pk):
    pedido = get_object_or_404(Pedido, pk=pk)

    if not pedido.pode_atribuir():
        messages.error(request, f'O Pedido #{pedido.id} já foi encerrado e não pode ter o entregador alterado.')
        return redirect('pedidos')

    bruto = (request.POST.get('entregador') or '').strip()

    if not bruto:
        if pedido.status == Pedido.EM_ROTA:
            messages.error(request, 'Pedidos que já saíram para entrega precisam ter um entregador.')
            return redirect('pedidos')
        entregador = None
    else:
        entregador = None
        if bruto.isascii() and bruto.isdigit():
            entregador = User.objects.filter(
                pk=int(bruto), is_active=True, perfil__tipo=ENTREGADOR
            ).first()
        if entregador is None:
            messages.error(request, 'Selecione um entregador válido.')
            return redirect('pedidos')

    pedido.entregador = entregador
    pedido.atribuido_em = timezone.now() if entregador else None
    pedido.save(update_fields=['entregador', 'atribuido_em'])

    if entregador:
        nome = entregador.first_name or entregador.username
        messages.success(request, f'Pedido #{pedido.id} atribuído a {nome}.')
    else:
        messages.success(request, f'Entregador removido do Pedido #{pedido.id}.')
    return redirect('pedidos')
