from django import forms

from .models import PRECO_MAXIMO, Produto


class ProdutoForm(forms.ModelForm):
    """Valida nome, descrição e preço no servidor (inclui full_clean do modelo)."""

    descricao = forms.CharField(required=False, max_length=300, label='Descrição')

    class Meta:
        model = Produto
        fields = ['nome', 'descricao', 'preco']

    def clean_nome(self):
        nome = (self.cleaned_data.get('nome') or '').strip()
        if not nome:
            raise forms.ValidationError('Informe o nome do produto.')
        return nome

    def clean_preco(self):
        preco = self.cleaned_data.get('preco')
        if preco is None or not preco.is_finite():
            raise forms.ValidationError('Informe um preço válido.')
        if preco <= 0:
            raise forms.ValidationError('O preço deve ser maior que zero.')
        if preco > PRECO_MAXIMO:
            raise forms.ValidationError(f'O preço máximo permitido é R$ {PRECO_MAXIMO}.')
        return preco
