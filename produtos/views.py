from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from usuarios.permissoes import ADMINISTRADOR, perfil_requerido

from .forms import ProdutoForm
from .models import Produto


def lista_produtos(request):
    produtos = Produto.objects.filter(ativo=True).order_by('id')
    return render(request, 'produtos/lista.html', {'produtos': produtos})


def _dados_do_formulario(request):
    """Aceita vírgula decimal (12,50) normalizando para ponto antes de validar."""
    dados = request.POST.copy()
    dados['preco'] = dados.get('preco', '').strip().replace(',', '.')
    return dados


def _mensagens_de_erro(request, form, prefixo):
    for erros in form.errors.values():
        for erro in erros:
            messages.error(request, f'{prefixo}: {erro}')


@require_POST
@perfil_requerido(ADMINISTRADOR)
def cadastrar_produto(request):
    form = ProdutoForm(_dados_do_formulario(request))
    if form.is_valid():
        form.save()
        messages.success(request, 'Produto cadastrado com sucesso!')
    else:
        _mensagens_de_erro(request, form, 'Não foi possível cadastrar')
    return redirect('lista_produtos')


@require_POST
@perfil_requerido(ADMINISTRADOR)
def editar_produto(request, pk):
    produto = get_object_or_404(Produto, pk=pk, ativo=True)
    dados = _dados_do_formulario(request)
    # Campos ausentes mantêm o valor atual.
    for campo in ('nome', 'descricao'):
        if campo not in dados:
            dados[campo] = getattr(produto, campo)
    form = ProdutoForm(dados, instance=produto)
    if form.is_valid():
        form.save()
        messages.success(request, 'Produto atualizado!')
    else:
        _mensagens_de_erro(request, form, 'Não foi possível salvar a edição')
    return redirect('lista_produtos')


@require_POST
@perfil_requerido(ADMINISTRADOR)
def excluir_produto(request, pk):
    produto = get_object_or_404(Produto, pk=pk, ativo=True)
    produto.ativo = False
    produto.save(update_fields=['ativo'])
    messages.success(request, 'Produto removido do catálogo.')
    return redirect('lista_produtos')
