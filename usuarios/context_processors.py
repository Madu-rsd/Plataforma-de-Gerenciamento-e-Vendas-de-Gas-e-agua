from django.conf import settings

from .permissoes import ADMINISTRADOR, CLIENTE, ENTREGADOR, tipo_usuario


def perfil_usuario(request):
    """Disponibiliza o tipo do usuário e o nome da empresa em todos os templates."""
    tipo = tipo_usuario(request.user)
    return {
        'NOME_EMPRESA': settings.NOME_EMPRESA,
        'tipo_usuario': tipo,
        'eh_administrador': tipo == ADMINISTRADOR,
        'eh_entregador': tipo == ENTREGADOR,
        'eh_cliente': tipo == CLIENTE,
    }
