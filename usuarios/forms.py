import re

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Perfil

PADRAO_CONTATO = re.compile(r'^[0-9()+\-\s]{8,20}$')


def validar_contato(valor):
    valor = (valor or '').strip()
    if not PADRAO_CONTATO.match(valor) or len(re.sub(r'\D', '', valor)) < 8:
        raise forms.ValidationError(
            'Informe um telefone válido, com DDD (ex.: (84) 99999-9999).'
        )
    return valor


def email_em_uso(email, excluir_pk=None):
    consulta = User.objects.filter(email__iexact=email)
    if excluir_pk:
        consulta = consulta.exclude(pk=excluir_pk)
    return consulta.exists()


class UsuarioForm(UserCreationForm):
    """Cadastro público: sempre cria um usuário do tipo Cliente."""
    nome = forms.CharField(max_length=150, label='Nome')
    email = forms.EmailField(label='E-mail')
    contato = forms.CharField(max_length=20, label='Contato')

    class Meta:
        model = User
        fields = ['username', 'nome', 'email']

    def clean_nome(self):
        nome = self.cleaned_data['nome'].strip()
        if not nome:
            raise forms.ValidationError('Informe o nome.')
        return nome

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if email_em_uso(email):
            raise forms.ValidationError('Este e-mail já está cadastrado.')
        return email

    def clean_contato(self):
        return validar_contato(self.cleaned_data.get('contato'))

    def tipo_do_perfil(self):
        return Perfil.CLIENTE

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.first_name = self.cleaned_data['nome']
        usuario.email = self.cleaned_data['email']

        if commit:
            usuario.save()
            Perfil.objects.update_or_create(
                usuario=usuario,
                defaults={
                    'contato': self.cleaned_data['contato'],
                    'tipo': self.tipo_do_perfil(),
                },
            )

        return usuario


class UsuarioAdminCriarForm(UsuarioForm):
    """Usado pelo administrador para criar clientes, entregadores e administradores."""
    tipo = forms.ChoiceField(choices=Perfil.TIPOS_USUARIO, label='Tipo de usuário')

    def tipo_do_perfil(self):
        return self.cleaned_data['tipo']


class UsuarioEdicaoForm(forms.Form):
    nome = forms.CharField(max_length=150, label='Nome')
    email = forms.EmailField(label='E-mail')
    contato = forms.CharField(max_length=20, label='Contato')
    tipo = forms.ChoiceField(choices=Perfil.TIPOS_USUARIO, label='Tipo de usuário')

    def __init__(self, *args, instance, **kwargs):
        self.instance = instance
        perfil = getattr(instance, 'perfil', None)
        kwargs.setdefault('initial', {
            'nome': instance.first_name,
            'email': instance.email,
            'contato': perfil.contato if perfil else '',
            'tipo': perfil.tipo if perfil else Perfil.CLIENTE,
        })
        super().__init__(*args, **kwargs)

    def clean_nome(self):
        nome = self.cleaned_data['nome'].strip()
        if not nome:
            raise forms.ValidationError('Informe o nome.')
        return nome

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if email_em_uso(email, excluir_pk=self.instance.pk):
            raise forms.ValidationError('Este e-mail já está cadastrado.')
        return email

    def clean_contato(self):
        return validar_contato(self.cleaned_data.get('contato'))

    def save(self):
        usuario = self.instance
        usuario.first_name = self.cleaned_data['nome']
        usuario.email = self.cleaned_data['email']
        usuario.save()
        Perfil.objects.update_or_create(
            usuario=usuario,
            defaults={
                'contato': self.cleaned_data['contato'],
                'tipo': self.cleaned_data['tipo'],
            },
        )
        return usuario
