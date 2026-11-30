from decimal import Decimal

from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from produtos.models import Produto
from usuarios.models import Perfil

QUANTIDADE_MAXIMA_POR_ITEM = 100
VALOR_MAXIMO_PEDIDO = Decimal('99999999.99')   # limite de valor_total (max_digits=10)
TROCO_MAXIMO = Decimal('999999.99')            # limite de troco_para (max_digits=8)


class Pedido(models.Model):
    PENDENTE = 'PENDENTE'
    EM_ROTA = 'EM_ROTA'
    ENTREGUE = 'ENTREGUE'
    CANCELADO = 'CANCELADO'

    STATUS_CHOICES = [
        (PENDENTE, 'Pendente'),
        (EM_ROTA, 'Saiu para Entrega'),
        (ENTREGUE, 'Entregue'),
        (CANCELADO, 'Cancelado'),
    ]
    PAGAMENTO_CHOICES = [
        ('PIX', 'PIX (Chave na entrega/QR Code)'),
        ('CARTAO', 'Cartão de Crédito/Débito na Entrega'),
        ('DINHEIRO', 'Dinheiro'),
    ]

    # Transições de status permitidas (de -> para).
    TRANSICOES = {
        PENDENTE: [EM_ROTA, CANCELADO],
        EM_ROTA: [ENTREGUE, CANCELADO],
        ENTREGUE: [],
        CANCELADO: [],
    }
    # Quais status cada perfil pode definir.
    STATUS_POR_PERFIL = {
        Perfil.ADMINISTRADOR: {EM_ROTA, ENTREGUE, CANCELADO},
        Perfil.ENTREGADOR: {EM_ROTA, ENTREGUE},
    }
    ROTULOS_ACAO = {
        EM_ROTA: 'Saiu para entrega',
        ENTREGUE: 'Marcar como entregue',
        CANCELADO: 'Cancelar pedido',
    }

    cliente = models.ForeignKey(User, on_delete=models.PROTECT, related_name='pedidos')
    entregador = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='entregas')
    atribuido_em = models.DateTimeField(null=True, blank=True)
    endereco_entrega = models.CharField(max_length=255)
    forma_pagamento = models.CharField(max_length=20, choices=PAGAMENTO_CHOICES, default='PIX')
    troco_para = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    valor_total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDENTE)
    criado_em = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Pedido #{self.id} - {self.cliente.username} ({self.get_status_display()})"

    def pode_atribuir(self):
        """O entregador só pode ser atribuído/alterado enquanto o pedido está aberto."""
        return self.status in (self.PENDENTE, self.EM_ROTA)

    def transicoes_permitidas(self, tipo):
        """Lista de (status, rótulo) que o perfil ``tipo`` pode aplicar agora."""
        permitidos = self.STATUS_POR_PERFIL.get(tipo, set())
        opcoes = []
        for novo in self.TRANSICOES.get(self.status, []):
            if novo not in permitidos:
                continue
            if novo == self.EM_ROTA and not self.entregador_id:
                continue  # só sai para entrega com entregador atribuído
            opcoes.append((novo, self.ROTULOS_ACAO[novo]))
        return opcoes


class ItemPedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name='itens')
    produto = models.ForeignKey(Produto, on_delete=models.PROTECT)
    quantidade = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(QUANTIDADE_MAXIMA_POR_ITEM)],
    )
    preco_unitario = models.DecimalField(max_digits=8, decimal_places=2)

    def subtotal(self):
        return self.quantidade * self.preco_unitario
