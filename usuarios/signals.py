from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Perfil


@receiver(post_save, sender=User)
def criar_perfil_do_usuario(sender, instance, created, **kwargs):
    """Todo usuário criado (cadastro, createsuperuser, admin) ganha um Perfil."""
    if created:
        tipo = Perfil.ADMINISTRADOR if instance.is_superuser else Perfil.CLIENTE
        Perfil.objects.get_or_create(usuario=instance, defaults={'tipo': tipo})
