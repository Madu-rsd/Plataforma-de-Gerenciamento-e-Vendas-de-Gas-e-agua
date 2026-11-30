"""
Configurações do projeto Fernando Água e Gás.

Variáveis de ambiente (arquivo .env, veja .env.example):
    SECRET_KEY            chave secreta (obrigatória fora do modo DEBUG)
    DEBUG                 True/False (padrão: False)
    ALLOWED_HOSTS         lista separada por vírgulas (obrigatória fora do modo DEBUG)
    CSRF_TRUSTED_ORIGINS  lista separada por vírgulas (opcional)
    SECURE_SSL_REDIRECT   True/False (padrão: True quando DEBUG=False)
"""

import os
import sys
import warnings
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / '.env')

TESTING = 'test' in sys.argv


def _env_bool(nome, padrao=False):
    valor = os.getenv(nome)
    if valor is None or not valor.strip():
        return padrao
    return valor.strip().lower() in ('1', 'true', 'yes', 'sim', 'on')


def _env_lista(nome):
    return [item.strip() for item in os.getenv(nome, '').split(',') if item.strip()]


DEBUG = _env_bool('DEBUG', False)

# SECRET_KEY: nunca usar um valor padrão previsível.
SECRET_KEY = (os.getenv('SECRET_KEY') or '').strip()
if not SECRET_KEY or SECRET_KEY == 'None':
    if DEBUG or TESTING:
        # Chave temporária apenas para desenvolvimento/testes (as sessões são
        # perdidas ao reiniciar o servidor).
        SECRET_KEY = get_random_secret_key()
        if DEBUG:
            warnings.warn(
                'SECRET_KEY não definida no .env: usando uma chave temporária. '
                'Crie o arquivo .env a partir do .env.example.',
                RuntimeWarning,
            )
    else:
        raise ImproperlyConfigured(
            'A variável SECRET_KEY não está definida. Copie o arquivo '
            '.env.example para .env e preencha a SECRET_KEY.'
        )

ALLOWED_HOSTS = _env_lista('ALLOWED_HOSTS')
if not ALLOWED_HOSTS and DEBUG:
    ALLOWED_HOSTS = ['localhost', '127.0.0.1', '[::1]']
if not ALLOWED_HOSTS and not DEBUG and not TESTING:
    raise ImproperlyConfigured(
        'Defina ALLOWED_HOSTS no .env quando DEBUG=False '
        '(exemplo: ALLOWED_HOSTS=meusite.com.br).'
    )

CSRF_TRUSTED_ORIGINS = _env_lista('CSRF_TRUSTED_ORIGINS')

NOME_EMPRESA = 'Fernando Água e Gás'


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'pedidos',
    'usuarios',
    'produtos',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'setup.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'Templates')],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'usuarios.context_processors.perfil_usuario',
            ],
        },
    },
]

WSGI_APPLICATION = 'setup.wsgi.application'


# Database
# https://docs.djangoproject.com/en/6.1/ref/settings/#databases

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}


# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Testes: hasher rápido (apenas quando rodando `manage.py test`)
if TESTING:
    PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']


# Internationalization
# https://docs.djangoproject.com/en/6.1/topics/i18n/

LANGUAGE_CODE = 'pt-br'

TIME_ZONE = 'America/Sao_Paulo'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.1/howto/static-files/

STATIC_URL = 'static/'

STATICFILES_DIRS = [
    BASE_DIR / 'static',
]

STATIC_ROOT = BASE_DIR / 'staticfiles'


# Email
# https://docs.djangoproject.com/en/6.1/topics/email/#topic-email-configuration

# O sistema não envia e-mails. Em desenvolvimento eles apareceriam no terminal;
# em produção usa-se SMTP (configure o servidor se um dia houver envio).
MAILERS = {
    'default': {
        'BACKEND': (
            'django.core.mail.backends.console.EmailBackend'
            if DEBUG or TESTING
            else 'django.core.mail.backends.smtp.EmailBackend'
        ),
    },
}


# Autenticação
LOGIN_URL = 'login'

# Proteção contra tentativas excessivas de login (por IP + e-mail)
LOGIN_MAX_TENTATIVAS = 5
LOGIN_BLOQUEIO_SEGUNDOS = 15 * 60


# Segurança em produção (DEBUG=False)
if not DEBUG and not TESTING:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = _env_bool('SECURE_SSL_REDIRECT', True)
    SECURE_HSTS_SECONDS = int(os.getenv('SECURE_HSTS_SECONDS', '3600'))
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_HSTS_INCLUDE_SUBDOMAINS = _env_bool('SECURE_HSTS_INCLUDE_SUBDOMAINS', False)
    SECURE_HSTS_PRELOAD = _env_bool('SECURE_HSTS_PRELOAD', False)
