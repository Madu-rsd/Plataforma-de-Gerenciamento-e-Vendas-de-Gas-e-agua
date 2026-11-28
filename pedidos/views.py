from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from decimal import Decimal, InvalidOperation
from .models import Pedido, ItemPedido
from produtos.models import Produto

@login_required
def gerenciar_pedidos(request):
    produtos = Produto.objects.filter(ativo=True)
    
    if request.method == 'POST':
        endereco = request.POST.get('endereco', '').strip()
        pagamento = request.POST.get('forma_pagamento', 'PIX')
        troco_str = request.POST.get('troco_para', '').replace(',', '.').strip()

        if len(endereco) < 5:
            messages.error(request, "Por favor, informe um endereço de entrega completo.")
            return redirect('pedidos')

        troco = None
        if pagamento == 'DINHEIRO' and troco_str:
            try:
                troco = Decimal(troco_str)
            except InvalidOperation:
                messages.error(request, "Valor de troco inválido.")
                return redirect('pedidos')

        itens_validos = []
        total = Decimal('0.00')
        for prod in produtos:
            qtd = int(request.POST.get(f'qtd_{prod.id}', 0) or 0)
            if qtd > 0:
                itens_validos.append((prod, qtd))
                total += prod.preco * qtd

        if not itens_validos:
            messages.error(request, "Selecione pelo menos 1 produto para finalizar o pedido.")
            return redirect('pedidos')

        if troco is not None and troco < total:
            messages.error(request, "O valor para troco deve ser maior ou igual ao total do pedido.")
            return redirect('pedidos')

        pedido = Pedido.objects.create(
            cliente=request.user,
            endereco_entrega=endereco,
            forma_pagamento=pagamento,
            troco_para=troco,
            valor_total=total
        )

        for prod, qtd in itens_validos:
            ItemPedido.objects.create(
                pedido=pedido,
                produto=prod,
                quantidade=qtd,
                preco_unitario=prod.preco
            )

        messages.success(request, f"Pedido #{pedido.id} realizado com sucesso! Total: R$ {total:.2f}")
        return redirect('pedidos')

    perfil = getattr(request.user, 'perfil', None)
    tipo = perfil.tipo if perfil else 'cliente'

    if tipo in ['admin', 'entregador'] or request.user.is_superuser:
        pedidos = Pedido.objects.all().order_by('-criado_em')
    else:
        pedidos = Pedido.objects.filter(cliente=request.user).order_by('-criado_em')

    return render(request, 'pedidos/pedidos.html', {
        'produtos': produtos,
        'pedidos': pedidos,
        'tipo_usuario': tipo
    })

@login_required
def atualizar_status_pedido(request, pk):
    pedido = get_object_or_404(Pedido, pk=pk)
    if request.method == 'POST':
        novo_status = request.POST.get('status')
        if novo_status in ['PENDENTE', 'EM_ROTA', 'ENTREGUE', 'CANCELADO']:
            pedido.status = novo_status
            pedido.entregador = request.user
            pedido.save()
            messages.success(request, f"Status do Pedido #{pedido.id} atualizado para {pedido.get_status_display()}.")
    return redirect('pedidos')