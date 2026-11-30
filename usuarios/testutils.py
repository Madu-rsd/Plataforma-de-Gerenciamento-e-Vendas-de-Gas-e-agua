"""Funções auxiliares usadas pelos testes automatizados dos três apps."""
from django.contrib.auth.models import User

from .models import Perfil

SENHA_TESTE = 'Senha#Teste123'


def criar_usuario(username, tipo=Perfil.CLIENTE, **extra):
    email = extra.pop('email', f'{username}@teste.com')
    usuario = User.objects.create_user(
        username, email, SENHA_TESTE,
        first_name=extra.pop('first_name', username.capitalize()), **extra
    )
    perfil = usuario.perfil          # criado pelo sinal post_save
    perfil.tipo = tipo
    perfil.contato = '(84) 99999-0000'
    perfil.save()
    return usuario


def criar_superusuario(username='super'):
    return User.objects.create_superuser(username, f'{username}@teste.com', SENHA_TESTE)
