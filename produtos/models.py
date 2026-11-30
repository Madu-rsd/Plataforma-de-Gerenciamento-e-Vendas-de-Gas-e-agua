from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

PRECO_MAXIMO = Decimal('99999.99')


class Produto(models.Model):
    nome = models.CharField(max_length=100)
    descricao = models.TextField(blank=True)
    preco = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01')), MaxValueValidator(PRECO_MAXIMO)],
    )
    ativo = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.nome} - R$ {self.preco}"
