"""Limite de tentativas de login (por IP + e-mail), usando o cache do Django."""
import hashlib
import time

from django.conf import settings
from django.core.cache import cache


def _chave(request, email):
    ip = request.META.get('REMOTE_ADDR', 'desconhecido')
    bruto = f'{ip}|{(email or "").strip().lower()}'
    return 'login:' + hashlib.sha256(bruto.encode()).hexdigest()


def segundos_bloqueado(request, email):
    """Segundos restantes de bloqueio (0 se o login está liberado)."""
    dados = cache.get(_chave(request, email))
    if not dados or dados['falhas'] < settings.LOGIN_MAX_TENTATIVAS:
        return 0
    restante = int(dados['ultima'] + settings.LOGIN_BLOQUEIO_SEGUNDOS - time.time())
    return max(restante, 0)


def registrar_falha(request, email):
    chave = _chave(request, email)
    dados = cache.get(chave) or {'falhas': 0, 'ultima': 0}
    dados['falhas'] += 1
    dados['ultima'] = time.time()
    cache.set(chave, dados, settings.LOGIN_BLOQUEIO_SEGUNDOS)


def limpar(request, email):
    cache.delete(_chave(request, email))
