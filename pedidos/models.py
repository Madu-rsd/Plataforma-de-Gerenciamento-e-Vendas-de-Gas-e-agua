from django.db import models
from django.contrib.auth.models import User
from produtos.models import Produto

class Pedido(models.Model):
    STATUS_CHOICES = [
        ('PENDENTE', 'Pendente'),
        ('EM_ROTA', 'Saiu para Entrega'),
        ('ENTREGUE', 'Entregue'),
        ('CANCELADO', 'Cancelado'),
    ]
    PAGAMENTO_CHOICES = [
        ('PIX', 'PIX (Chave na entrega/QR Code)'),
        ('CARTAO', 'Cartão de Crédito/Débito na Entrega'),
        ('DINHEIRO', 'Dinheiro'),
    ]

    cliente = models.ForeignKey(User, on_delete=models.CASCADE, related_name='pedidos')
    entregador = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='entregas')
    endereco_entrega = models.CharField(max_length=255)
    forma_pagamento = models.CharField(max_length=20, choices=PAGAMENTO_CHOICES, default='PIX')
    troco_para = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    valor_total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDENTE')
    criado_em = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Pedido #{self.id} - {self.cliente.username} ({self.get_status_display()})"

class ItemPedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name='itens')
    produto = models.ForeignKey(Produto, on_delete=models.PROTECT)
    quantidade = models.PositiveIntegerField(default=1)
    preco_unitario = models.DecimalField(max_digits=8, decimal_places=2)

    def subtotal(self):
        return self.quantidade * self.preco_unitario