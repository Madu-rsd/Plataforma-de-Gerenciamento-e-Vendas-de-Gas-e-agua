from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import seguranca
from .forms import UsuarioAdminCriarForm, UsuarioEdicaoForm, UsuarioForm
from .models import Perfil
from .permissoes import ADMINISTRADOR, perfil_requerido


def _proximo_seguro(request):
    """Devolve o parâmetro ``next`` somente se apontar para este mesmo site."""
    destino = request.POST.get('next') or request.GET.get('next') or ''
    permitido = url_has_allowed_host_and_scheme(
        destino,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    )
    return destino if destino and permitido else ''


@login_required
def dashboard(request):
    return render(request, 'usuarios/dashboard.html')


@login_required
def painel_usuario(request):
    return redirect('tela_inicial')


def login_view(request):
    proximo = _proximo_seguro(request)

    if request.user.is_authenticated:
        return redirect(proximo or 'painel_usuario')

    contexto = {'next': proximo}

    if request.method == 'POST':
        email = (request.POST.get('email') or '').strip()
        senha = request.POST.get('senha') or ''

        restante = seguranca.segundos_bloqueado(request, email)
        if restante:
            minutos = max(1, (restante + 59) // 60)
            contexto['erro'] = (
                f'Muitas tentativas de login. Tente novamente em {minutos} minuto(s).'
            )
            return render(request, 'usuarios/login.html', contexto, status=429)

        usuario_cadastrado = (
            User.objects.filter(email__iexact=email).first() if email else None
        )

        if usuario_cadastrado:
            usuario = authenticate(
                request,
                username=usuario_cadastrado.username,
                password=senha
            )

            if usuario is not None:
                seguranca.limpar(request, email)
                login(request, usuario)
                return redirect(proximo or 'painel_usuario')

        seguranca.registrar_falha(request, email)
        contexto['erro'] = 'E-mail ou senha inválidos.'
        return render(request, 'usuarios/login.html', contexto)

    return render(request, 'usuarios/login.html', contexto)


def cadastro_view(request):
    if request.user.is_authenticated:
        return redirect('painel_usuario')

    if request.method == 'POST':
        form = UsuarioForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(request, 'Cadastro realizado com sucesso! Faça login para continuar.')
            return redirect('login')
    else:
        form = UsuarioForm()

    return render(request, 'usuarios/cadastro.html', {'form': form})


@require_POST
def logout_view(request):
    logout(request)
    return redirect('login')


# ---------------------------------------------------------------------------
# Gerenciamento de usuários (somente administrador)
# ---------------------------------------------------------------------------

@perfil_requerido(ADMINISTRADOR)
def gerenciar_usuarios(request):
    usuarios = (
        User.objects.select_related('perfil')
        .annotate(total_pedidos=Count('pedidos', distinct=True))
        .order_by('first_name', 'username')
    )
    tipo = request.GET.get('tipo', '')
    if tipo in dict(Perfil.TIPOS_USUARIO):
        usuarios = usuarios.filter(perfil__tipo=tipo)
    return render(request, 'usuarios/gerenciar.html', {
        'usuarios': usuarios,
        'tipo_filtro': tipo,
        'tipos': Perfil.TIPOS_USUARIO,
    })


@perfil_requerido(ADMINISTRADOR)
def usuario_novo(request):
    if request.method == 'POST':
        form = UsuarioAdminCriarForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            messages.success(request, f'Usuário {usuario.username} criado com sucesso.')
            return redirect('gerenciar_usuarios')
    else:
        form = UsuarioAdminCriarForm()
    return render(request, 'usuarios/form_admin.html', {
        'form': form, 'titulo': 'Novo usuário', 'botao': 'Criar usuário',
    })


def _pode_gerenciar(request, alvo):
    """Administradores comuns não alteram superusuários nem a si mesmos."""
    if alvo.is_superuser and not request.user.is_superuser:
        return False
    return True


@perfil_requerido(ADMINISTRADOR)
def usuario_editar(request, pk):
    alvo = get_object_or_404(User.objects.select_related('perfil'), pk=pk)
    if not _pode_gerenciar(request, alvo):
        messages.error(request, 'Você não tem permissão para alterar este usuário.')
        return redirect('gerenciar_usuarios')

    if request.method == 'POST':
        form = UsuarioEdicaoForm(request.POST, instance=alvo)
        if form.is_valid():
            if alvo.pk == request.user.pk and form.cleaned_data['tipo'] != ADMINISTRADOR \
                    and not request.user.is_superuser:
                form.add_error('tipo', 'Você não pode remover o seu próprio acesso de administrador.')
            else:
                form.save()
                messages.success(request, f'Usuário {alvo.username} atualizado.')
                return redirect('gerenciar_usuarios')
    else:
        form = UsuarioEdicaoForm(instance=alvo)
    return render(request, 'usuarios/form_admin.html', {
        'form': form, 'titulo': f'Editar usuário: {alvo.username}', 'botao': 'Salvar alterações',
        'edicao': True,
    })


@require_POST
@perfil_requerido(ADMINISTRADOR)
def usuario_alternar_ativo(request, pk):
    alvo = get_object_or_404(User, pk=pk)
    if alvo.pk == request.user.pk:
        messages.error(request, 'Você não pode desativar a sua própria conta.')
    elif not _pode_gerenciar(request, alvo):
        messages.error(request, 'Você não tem permissão para alterar este usuário.')
    else:
        alvo.is_active = not alvo.is_active
        alvo.save(update_fields=['is_active'])
        estado = 'ativado' if alvo.is_active else 'desativado'
        messages.success(request, f'Usuário {alvo.username} {estado}.')
    return redirect('gerenciar_usuarios')
