from django.urls import path
from django.views.generic import RedirectView

from . import views

urlpatterns = [
    path('', views.gerenciar_pedidos, name='pedidos'),
    path('lista/', RedirectView.as_view(pattern_name='pedidos', query_string=True), name='lista_pedidos'),
    path('status/<int:pk>/', views.atualizar_status_pedido, name='atualizar_status_pedido'),
    path('atribuir/<int:pk>/', views.atribuir_entregador, name='atribuir_entregador'),
]
