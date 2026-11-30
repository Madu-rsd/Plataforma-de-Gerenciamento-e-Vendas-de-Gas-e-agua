from django.urls import path
from . import views

urlpatterns = [
    path('', views.login_view, name='login'),
    path('inicio/', views.dashboard, name='tela_inicial'),
    path('cadastro/', views.cadastro_view, name='cadastro'),
    path('painel/', views.painel_usuario, name='painel_usuario'),
    path('logout/', views.logout_view, name='logout'),

    # Gerenciamento de usuários (somente administrador)
    path('usuarios/', views.gerenciar_usuarios, name='gerenciar_usuarios'),
    path('usuarios/novo/', views.usuario_novo, name='usuario_novo'),
    path('usuarios/<int:pk>/editar/', views.usuario_editar, name='usuario_editar'),
    path('usuarios/<int:pk>/ativo/', views.usuario_alternar_ativo, name='usuario_alternar_ativo'),
]
