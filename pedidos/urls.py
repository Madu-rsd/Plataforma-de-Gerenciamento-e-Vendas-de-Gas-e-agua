from django.urls import path
from . import views

urlpatterns = [
    path('', views.gerenciar_pedidos, name='pedidos'),
    path('lista/', views.gerenciar_pedidos, name='lista_pedidos'),
    path('status/<int:pk>/', views.atualizar_status_pedido, name='atualizar_status_pedido'),
]