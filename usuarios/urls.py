from django.urls import path
from . import views

urlpatterns = [
    path('', views.login_view, name='login'),
    path('inicio/', views.dashboard, name='tela_inicial'),
    path('cadastro/', views.cadastro_view, name='cadastro'),
    path('painel/', views.painel_usuario, name='painel_usuario'),
    path('logout/', views.logout_view, name='logout'),
]