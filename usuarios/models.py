from django.contrib.auth.models import User
from django.db import models


class Perfil(models.Model):
    CLIENTE = 'cliente'
    ENTREGADOR = 'entregador'
    ADMINISTRADOR = 'administrador'

    TIPOS_USUARIO = [
        (CLIENTE, 'Cliente'),
        (ENTREGADOR, 'Entregador'),
        (ADMINISTRADOR, 'Administrador'),
    ]

    usuario = models.OneToOneField(
        User,
        on_delete=models.CASCADE
    )
    contato = models.CharField(max_length=20, blank=True, default='')
    tipo = models.CharField(
        max_length=20,
        choices=TIPOS_USUARIO,
        default=CLIENTE
    )

    def __str__(self):
        return self.usuario.username
