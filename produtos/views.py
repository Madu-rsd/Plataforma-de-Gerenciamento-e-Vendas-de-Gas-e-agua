from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from decimal import Decimal, InvalidOperation
from .models import Produto

def lista_produtos(request):
    produtos = Produto.objects.filter(ativo=True)
    return render(request, 'produtos/lista.html', {'produtos': produtos})

@login_required
def cadastrar_produto(request):
    if request.method == 'POST':
        nome = request.POST.get('nome', '').strip()
        descricao = request.POST.get('descricao', '').strip()
        preco_str = request.POST.get('preco', '').replace(',', '.')

        try:
            preco = Decimal(preco_str)
            if not nome or preco <= 0:
                raise ValueError("Dados inválidos")
        except (InvalidOperation, ValueError):
            messages.error(request, "Erro: Informe um nome válido e um preço maior que zero.")
            return redirect('lista_produtos')

        Produto.objects.create(nome=nome, descricao=descricao, preco=preco)
        messages.success(request, "Produto cadastrado com sucesso!")
    return redirect('lista_produtos')

@login_required
def editar_produto(request, pk):
    produto = get_object_or_404(Produto, pk=pk)
    if request.method == 'POST':
        produto.nome = request.POST.get('nome', produto.nome).strip()
        try:
            novo_preco = Decimal(request.POST.get('preco', '').replace(',', '.'))
            if novo_preco <= 0:
                raise ValueError()
            produto.preco = novo_preco
            produto.save()
            messages.success(request, "Produto atualizado!")
        except (InvalidOperation, ValueError):
            messages.error(request, "Erro na edição: informe um preço válido.")
    return redirect('lista_produtos')

@login_required
def excluir_produto(request, pk):
    produto = get_object_or_404(Produto, pk=pk)
    if request.method == 'POST':
        produto.ativo = False
        produto.save()
        messages.success(request, "Produto removido do catálogo.")
    return redirect('lista_produtos')