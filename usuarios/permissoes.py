"""Regras de autorização por perfil, aplicadas SEMPRE no back-end."""
from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

from .models import Perfil

CLIENTE = Perfil.CLIENTE
ENTREGADOR = Perfil.ENTREGADOR
ADMINISTRADOR = Perfil.ADMINISTRADOR


def tipo_usuario(user):
    """Retorna o tipo efetivo do usuário (ou None se anônimo).

    Superusuários são sempre administradores. Usuários sem Perfil são tratados
    como clientes (o perfil nunca concede mais acesso do que o necessário).
    """
    if not getattr(user, 'is_authenticated', False):
        return None
    if user.is_superuser:
        return ADMINISTRADOR
    perfil = getattr(user, 'perfil', None)
    return perfil.tipo if perfil else CLIENTE


def perfil_requerido(*tipos):
    """Decorator: exige login e que o tipo do usuário esteja em ``tipos``.

    Anônimo -> redireciona para o login. Perfil sem permissão -> 403.
    """
    def decorador(view):
        @wraps(view)
        def envoltorio(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if tipo_usuario(request.user) not in tipos:
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return envoltorio
    return decorador
