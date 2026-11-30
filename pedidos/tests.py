from decimal import Decimal

from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from produtos.models import Produto
from usuarios.models import Perfil
from usuarios.testutils import SENHA_TESTE, criar_superusuario, criar_usuario

from .models import ItemPedido, Pedido


class PedidosBase(TestCase):
    def setUp(self):
        self.adm = criar_usuario('adm', Perfil.ADMINISTRADOR)
        self.cliente = criar_usuario('cli', Perfil.CLIENTE, first_name='Maria')
        self.cliente2 = criar_usuario('cli2', Perfil.CLIENTE, first_name='Joana')
        self.ent = criar_usuario('ent', Perfil.ENTREGADOR, first_name='Carlos')
        self.ent2 = criar_usuario('ent2', Perfil.ENTREGADOR, first_name='Pedro')
        self.gas = Produto.objects.create(nome='Botijão P13', preco=Decimal('120.00'))
        self.agua = Produto.objects.create(nome='Garrafão de Água 20L', preco=Decimal('15.00'))

    def fazer_pedido(self, cliente=None, **extra):
        cliente = cliente or self.cliente
        self.client.force_login(cliente)
        dados = {'endereco': 'Rua das Flores, 120 - Centro', 'forma_pagamento': 'PIX',
                 f'qtd_{self.gas.id}': '2', f'qtd_{self.agua.id}': '1'}
        dados.update(extra)
        return self.client.post(reverse('pedidos'), dados, follow=True)

    def criar_pedido(self, cliente=None, **campos):
        pedido = Pedido.objects.create(cliente=cliente or self.cliente, endereco_entrega='Rua A, 1',
                                       valor_total=Decimal('135.00'), **campos)
        ItemPedido.objects.create(pedido=pedido, produto=self.gas, quantidade=1, preco_unitario=Decimal('120.00'))
        ItemPedido.objects.create(pedido=pedido, produto=self.agua, quantidade=1, preco_unitario=Decimal('15.00'))
        return pedido

    def mensagens(self, resposta):
        return [str(m) for m in resposta.context['messages']]

    def status_de(self, pedido):
        pedido.refresh_from_db()
        return pedido.status


class CriacaoDePedidoTests(PedidosBase):
    def test_pedido_valido_grava_pedido_itens_e_total_calculado_no_servidor(self):
        resposta = self.fazer_pedido()
        pedido = Pedido.objects.get()
        self.assertContains(resposta, f'Pedido #{pedido.id} realizado com sucesso! Total: R$ 255,00')
        self.assertEqual(pedido.cliente, self.cliente)
        self.assertEqual(pedido.valor_total, Decimal('255.00'))            # 2x120 + 1x15
        self.assertEqual(pedido.status, Pedido.PENDENTE)
        self.assertIsNone(pedido.entregador)
        itens = sorted((i.produto_id, i.quantidade, i.preco_unitario) for i in pedido.itens.all())
        self.assertEqual(itens, sorted([(self.gas.id, 2, Decimal('120.00')), (self.agua.id, 1, Decimal('15.00'))]))

    def test_preco_do_item_fica_congelado_apos_mudanca_de_preco(self):
        self.fazer_pedido()
        self.gas.preco = Decimal('200.00')
        self.gas.save()
        pedido = Pedido.objects.get()
        self.assertEqual(pedido.itens.get(produto=self.gas).preco_unitario, Decimal('120.00'))
        self.assertEqual(pedido.valor_total, Decimal('255.00'))

    def test_cliente_nao_consegue_enviar_preco_ou_total_proprios(self):
        self.fazer_pedido(valor_total='0.01', preco_unitario='0.01', status='ENTREGUE', entregador=self.ent.pk)
        pedido = Pedido.objects.get()
        self.assertEqual((pedido.valor_total, pedido.status, pedido.entregador), (Decimal('255.00'), 'PENDENTE', None))

    def test_pagamento_em_dinheiro_com_troco_valido(self):
        self.fazer_pedido(forma_pagamento='DINHEIRO', troco_para='300,00')
        pedido = Pedido.objects.get()
        self.assertEqual((pedido.forma_pagamento, pedido.troco_para), ('DINHEIRO', Decimal('300.00')))

    def test_troco_e_ignorado_quando_o_pagamento_nao_e_dinheiro(self):
        self.fazer_pedido(forma_pagamento='PIX', troco_para='300')
        self.assertIsNone(Pedido.objects.get().troco_para)

    def test_dados_invalidos_sao_recusados_sem_erro_500(self):
        g, a = f'qtd_{self.gas.id}', f'qtd_{self.agua.id}'
        casos = {
            'endereço curto': {'endereco': 'abc'},
            'endereço vazio': {'endereco': '   '},
            'endereço longo demais': {'endereco': 'x' * 256},
            'nenhum produto': {g: '0', a: '0'},
            'quantidade negativa': {g: '-3', a: '0'},
            'quantidade com letras': {g: 'abc'},
            'quantidade decimal': {g: '1.5'},
            'quantidade com dígito unicode': {g: '²'},
            'quantidade NaN': {g: 'NaN'},
            'quantidade acima do máximo (101)': {g: '101'},
            'quantidade gigante': {g: '99999999'},
            'pagamento inválido': {'forma_pagamento': 'BITCOIN'},
            'troco menor que o total': {'forma_pagamento': 'DINHEIRO', 'troco_para': '100'},
            'troco com letras': {'forma_pagamento': 'DINHEIRO', 'troco_para': 'abc'},
            'troco NaN': {'forma_pagamento': 'DINHEIRO', 'troco_para': 'NaN'},
            'troco Infinity': {'forma_pagamento': 'DINHEIRO', 'troco_para': 'Infinity'},
            'troco negativo': {'forma_pagamento': 'DINHEIRO', 'troco_para': '-5'},
            'troco gigante': {'forma_pagamento': 'DINHEIRO', 'troco_para': '1000000000000'},
            'troco com 3 casas': {'forma_pagamento': 'DINHEIRO', 'troco_para': '300.123'},
        }
        for nome, alteracao in casos.items():
            with self.subTest(nome):
                resposta = self.fazer_pedido(**alteracao)
                self.assertEqual(resposta.status_code, 200)
                self.assertEqual(Pedido.objects.count(), 0, nome)
                self.assertEqual(ItemPedido.objects.count(), 0, nome)
                self.assertTrue(any(m for m in self.mensagens(resposta)), nome)

    def test_valor_total_acima_do_limite_do_banco_e_recusado(self):
        produtos = [Produto.objects.create(nome=f'Caro {i}', preco=Decimal('99999.99')) for i in range(11)]
        dados = {f'qtd_{p.id}': '100' for p in produtos}          # 11 x 100 x 99.999,99 > 99.999.999,99
        dados.update({f'qtd_{self.gas.id}': '0', f'qtd_{self.agua.id}': '0'})
        resposta = self.fazer_pedido(**dados)
        self.assertEqual(Pedido.objects.count(), 0)
        self.assertTrue(any('limite' in m for m in self.mensagens(resposta)))

    def test_paginas_continuam_abrindo_apos_tentativas_extremas(self):
        self.fazer_pedido(**{f'qtd_{self.gas.id}': '99999999'})
        for usuario in (self.cliente, self.adm):
            self.client.force_login(usuario)
            self.assertEqual(self.client.get(reverse('pedidos')).status_code, 200)

    def test_quantidade_maxima_permitida_e_aceita(self):
        self.fazer_pedido(**{f'qtd_{self.gas.id}': '100', f'qtd_{self.agua.id}': '0'})
        self.assertEqual(Pedido.objects.get().valor_total, Decimal('12000.00'))

    def test_produto_inativo_ou_inexistente_nao_entra_no_pedido(self):
        oculto = Produto.objects.create(nome='Oculto', preco=Decimal('1.00'), ativo=False)
        self.fazer_pedido(**{f'qtd_{oculto.id}': '3', 'qtd_99999': '4'})
        pedido = Pedido.objects.get()
        self.assertEqual(pedido.itens.count(), 2)
        self.assertEqual(pedido.valor_total, Decimal('255.00'))

    def test_dados_do_pedido_persistem_e_sao_exibidos_ao_cliente(self):
        self.fazer_pedido()
        self.client.logout()
        self.client.force_login(self.cliente)
        resposta = self.client.get(reverse('pedidos'))
        self.assertContains(resposta, 'Rua das Flores, 120 - Centro')
        self.assertContains(resposta, '2x')
        self.assertContains(resposta, 'R$ 255,00')

    def test_somente_cliente_cria_pedidos(self):
        dados = {'endereco': 'Rua das Flores, 120', 'forma_pagamento': 'PIX', f'qtd_{self.gas.id}': '1'}
        for usuario in (self.adm, self.ent, criar_superusuario()):
            with self.subTest(usuario.username):
                self.client.force_login(usuario)
                self.assertEqual(self.client.post(reverse('pedidos'), dados).status_code, 403)
        self.assertEqual(Pedido.objects.count(), 0)

    def test_anonimo_nao_cria_pedido(self):
        resposta = self.client.post(reverse('pedidos'), {'endereco': 'Rua das Flores', f'qtd_{self.gas.id}': '1'})
        self.assertEqual(resposta.status_code, 302)
        self.assertEqual(Pedido.objects.count(), 0)

    def test_pedido_e_atomico_se_um_item_for_invalido(self):
        from unittest import mock
        with mock.patch.object(ItemPedido, 'full_clean', side_effect=__import__('django').core.exceptions.ValidationError('falha')):
            self.fazer_pedido()
        self.assertEqual(Pedido.objects.count(), 0)          # nada fica pela metade


class VisibilidadeDePedidosTests(PedidosBase):
    def setUp(self):
        super().setUp()
        self.p_maria = self.criar_pedido(self.cliente, entregador=self.ent)
        self.p_joana = self.criar_pedido(self.cliente2)

    def ids(self, usuario):
        self.client.force_login(usuario)
        resposta = self.client.get(reverse('pedidos'))
        self.assertEqual(resposta.status_code, 200)
        return {p.id for p in (resposta.context.get('pedidos') or [])} | \
               {p.id for p in (resposta.context.get('em_andamento') or [])} | \
               {p.id for p in (resposta.context.get('concluidos') or [])}

    def test_cada_perfil_ve_somente_o_que_pode(self):
        self.assertEqual(self.ids(self.cliente), {self.p_maria.id})
        self.assertEqual(self.ids(self.cliente2), {self.p_joana.id})
        self.assertEqual(self.ids(self.ent), {self.p_maria.id})          # só o atribuído a ele
        self.assertEqual(self.ids(self.ent2), set())
        self.assertEqual(self.ids(self.adm), {self.p_maria.id, self.p_joana.id})
        self.assertEqual(self.ids(criar_superusuario()), {self.p_maria.id, self.p_joana.id})

    def test_cliente_nao_ve_dados_de_outro_cliente_nem_controles_administrativos(self):
        self.client.force_login(self.cliente)
        html = self.client.get(reverse('pedidos')).content.decode()
        self.assertNotIn('Joana', html)
        self.assertNotIn(f'Pedido #{self.p_joana.id}', html)
        self.assertNotIn(reverse('atribuir_entregador', args=[self.p_maria.id]), html)
        self.assertNotIn(reverse('atualizar_status_pedido', args=[self.p_maria.id]), html)
        self.assertNotIn('Contato do cliente', html)

    def test_entregador_ve_endereco_e_contato_do_cliente_apenas_dos_seus_pedidos(self):
        self.client.force_login(self.ent)
        html = self.client.get(reverse('pedidos')).content.decode()
        self.assertIn('Rua A, 1', html)
        self.assertIn('Maria', html)
        self.assertIn('(84) 99999-0000', html)
        self.assertNotIn('Joana', html)

    def test_filtros_do_administrador(self):
        self.client.force_login(self.adm)
        resposta = self.client.get(reverse('pedidos') + f'?entregador={self.ent.id}')
        self.assertEqual({p.id for p in resposta.context['pedidos']}, {self.p_maria.id})
        resposta = self.client.get(reverse('pedidos') + '?entregador=sem')
        self.assertEqual({p.id for p in resposta.context['pedidos']}, {self.p_joana.id})
        Pedido.objects.filter(pk=self.p_joana.pk).update(status=Pedido.ENTREGUE)
        resposta = self.client.get(reverse('pedidos') + '?status=ENTREGUE')
        self.assertEqual({p.id for p in resposta.context['pedidos']}, {self.p_joana.id})
        # filtros inválidos não quebram a página
        self.assertEqual(self.client.get(reverse('pedidos') + '?status=XX&entregador=abc').status_code, 200)

    def test_resumo_de_entregas_em_aberto_por_entregador(self):
        self.client.force_login(self.adm)
        resposta = self.client.get(reverse('pedidos'))
        resumo = {e.username: e.em_aberto for e in resposta.context['entregadores']}
        self.assertEqual(resumo, {'ent': 1, 'ent2': 0})

    def test_numero_de_consultas_nao_cresce_com_a_quantidade_de_pedidos(self):
        self.client.force_login(self.adm)
        self.client.get(reverse('pedidos'))  # aquece caches
        with CaptureQueriesContext(connection) as poucos:
            self.client.get(reverse('pedidos'))
        for _ in range(15):
            self.criar_pedido(self.cliente, entregador=self.ent)
        with CaptureQueriesContext(connection) as muitos:
            self.client.get(reverse('pedidos'))
        self.assertEqual(len(poucos), len(muitos))

    def test_lista_pedidos_antiga_redireciona(self):
        self.client.force_login(self.cliente)
        self.assertRedirects(self.client.get(reverse('lista_pedidos')), reverse('pedidos'))


class AtribuicaoDeEntregadorTests(PedidosBase):
    def setUp(self):
        super().setUp()
        self.pedido = self.criar_pedido()
        self.url = reverse('atribuir_entregador', args=[self.pedido.pk])

    def test_administrador_atribui_e_altera_o_entregador(self):
        self.client.force_login(self.adm)
        resposta = self.client.post(self.url, {'entregador': self.ent.pk}, follow=True)
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.entregador, self.ent)
        self.assertIsNotNone(self.pedido.atribuido_em)
        self.assertContains(resposta, 'atribuído a Carlos')
        self.client.post(self.url, {'entregador': self.ent2.pk})
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.entregador, self.ent2)

    def test_atribuicao_pode_ser_removida_enquanto_pendente(self):
        self.client.force_login(self.adm)
        self.client.post(self.url, {'entregador': self.ent.pk})
        self.client.post(self.url, {'entregador': ''})
        self.pedido.refresh_from_db()
        self.assertIsNone(self.pedido.entregador)
        self.assertIsNone(self.pedido.atribuido_em)

    def test_nao_remove_entregador_de_pedido_que_ja_saiu_para_entrega(self):
        Pedido.objects.filter(pk=self.pedido.pk).update(entregador=self.ent, status=Pedido.EM_ROTA)
        self.client.force_login(self.adm)
        self.client.post(self.url, {'entregador': ''})
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.entregador, self.ent)

    def test_pedido_encerrado_nao_muda_de_entregador(self):
        for status in (Pedido.ENTREGUE, Pedido.CANCELADO):
            with self.subTest(status):
                Pedido.objects.filter(pk=self.pedido.pk).update(entregador=self.ent, status=status)
                self.client.force_login(self.adm)
                self.client.post(self.url, {'entregador': self.ent2.pk})
                self.pedido.refresh_from_db()
                self.assertEqual(self.pedido.entregador, self.ent)

    def test_somente_entregadores_ativos_podem_ser_atribuidos(self):
        inativo = criar_usuario('ent_off', Perfil.ENTREGADOR)
        inativo.is_active = False
        inativo.save()
        self.client.force_login(self.adm)
        for valor in (self.cliente.pk, self.adm.pk, inativo.pk, 99999, 'abc', '1; DROP TABLE', '²'):
            with self.subTest(valor):
                resposta = self.client.post(self.url, {'entregador': valor}, follow=True)
                self.pedido.refresh_from_db()
                self.assertIsNone(self.pedido.entregador)
                self.assertTrue(any('entregador válido' in m for m in self.mensagens(resposta)))

    def test_cliente_e_entregador_nao_atribuem(self):
        for usuario in (self.cliente, self.ent):
            self.client.force_login(usuario)
            self.assertEqual(self.client.post(self.url, {'entregador': self.ent.pk}).status_code, 403)
        self.pedido.refresh_from_db()
        self.assertIsNone(self.pedido.entregador)

    def test_exige_post_e_pedido_existente(self):
        self.client.force_login(self.adm)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(self.client.post(reverse('atribuir_entregador', args=[99999]), {'entregador': self.ent.pk}).status_code, 404)

    def test_entregador_so_ve_o_pedido_depois_da_atribuicao(self):
        self.client.force_login(self.ent)
        self.assertEqual(len(self.client.get(reverse('pedidos')).context['em_andamento']), 0)
        self.client.force_login(self.adm)
        self.client.post(self.url, {'entregador': self.ent.pk})
        self.client.force_login(self.ent)
        self.assertEqual([p.id for p in self.client.get(reverse('pedidos')).context['em_andamento']], [self.pedido.id])


class AtualizacaoDeStatusTests(PedidosBase):
    def setUp(self):
        super().setUp()
        self.pedido = self.criar_pedido(entregador=self.ent)
        self.url = reverse('atualizar_status_pedido', args=[self.pedido.pk])

    def post_status(self, usuario, status, url=None):
        self.client.force_login(usuario)
        return self.client.post(url or self.url, {'status': status}, follow=True)

    def test_entregador_atribuido_conclui_o_ciclo_da_entrega(self):
        self.post_status(self.ent, 'EM_ROTA')
        self.assertEqual(self.status_de(self.pedido), 'EM_ROTA')
        resposta = self.post_status(self.ent, 'ENTREGUE')
        self.assertEqual(self.status_de(self.pedido), 'ENTREGUE')
        self.assertContains(resposta, 'atualizado para Entregue')

    def test_atualizacao_nao_troca_o_entregador_responsavel(self):
        self.post_status(self.adm, 'EM_ROTA')
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.entregador, self.ent)       # o admin não "vira" entregador

    def test_entregador_nao_atribuido_nao_altera_pedido_alheio(self):
        resposta = self.post_status(self.ent2, 'EM_ROTA')
        self.assertEqual(resposta.status_code, 404)
        self.assertEqual(self.status_de(self.pedido), 'PENDENTE')
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.entregador, self.ent)

    def test_entregador_nao_cancela_pedido(self):
        resposta = self.post_status(self.ent, 'CANCELADO')
        self.assertEqual(self.status_de(self.pedido), 'PENDENTE')
        self.assertTrue(any('Não é possível alterar' in m for m in self.mensagens(resposta)))

    def test_cliente_nao_altera_status_nem_do_proprio_pedido(self):
        for status in ('EM_ROTA', 'ENTREGUE', 'CANCELADO'):
            with self.subTest(status):
                self.assertEqual(self.post_status(self.cliente, status).status_code, 403)
                self.assertEqual(self.status_de(self.pedido), 'PENDENTE')
        self.assertEqual(self.post_status(self.cliente2, 'ENTREGUE').status_code, 403)
        self.assertEqual(self.status_de(self.pedido), 'PENDENTE')

    def test_administrador_gerencia_pedidos_inclusive_cancelando(self):
        self.post_status(self.adm, 'EM_ROTA')
        self.assertEqual(self.status_de(self.pedido), 'EM_ROTA')
        self.post_status(self.adm, 'CANCELADO')
        self.assertEqual(self.status_de(self.pedido), 'CANCELADO')

    def test_superusuario_tambem_gerencia_pedidos(self):
        self.post_status(criar_superusuario(), 'CANCELADO')
        self.assertEqual(self.status_de(self.pedido), 'CANCELADO')

    def test_nao_sai_para_entrega_sem_entregador_atribuido(self):
        sem_entregador = self.criar_pedido(self.cliente2)
        url = reverse('atualizar_status_pedido', args=[sem_entregador.pk])
        resposta = self.post_status(self.adm, 'EM_ROTA', url)
        self.assertEqual(self.status_de(sem_entregador), 'PENDENTE')
        self.assertTrue(any('Não é possível alterar' in m for m in self.mensagens(resposta)))

    def test_transicoes_incoerentes_sao_bloqueadas(self):
        incoerentes = [
            ('PENDENTE', 'ENTREGUE'), ('PENDENTE', 'PENDENTE'),
            ('EM_ROTA', 'PENDENTE'), ('ENTREGUE', 'PENDENTE'), ('ENTREGUE', 'EM_ROTA'),
            ('ENTREGUE', 'CANCELADO'), ('CANCELADO', 'PENDENTE'), ('CANCELADO', 'ENTREGUE'),
        ]
        for origem, destino in incoerentes:
            with self.subTest(f'{origem}->{destino}'):
                Pedido.objects.filter(pk=self.pedido.pk).update(status=origem)
                self.post_status(self.adm, destino)
                self.assertEqual(self.status_de(self.pedido), origem)

    def test_status_invalido_ou_ausente_e_ignorado(self):
        for valor in ('HACK', '', 'pendente', 'EM_ROTA; DROP TABLE'):
            with self.subTest(valor):
                self.assertEqual(self.post_status(self.adm, valor).status_code, 200)
                self.assertEqual(self.status_de(self.pedido), 'PENDENTE')

    def test_exige_post_e_pedido_existente(self):
        self.client.force_login(self.adm)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(self.post_status(self.adm, 'EM_ROTA', reverse('atualizar_status_pedido', args=[99999])).status_code, 404)

    def test_anonimo_e_redirecionado_e_nada_muda(self):
        self.client.logout()
        resposta = self.client.post(self.url, {'status': 'CANCELADO'})
        self.assertEqual(resposta.status_code, 302)
        self.assertEqual(self.status_de(self.pedido), 'PENDENTE')

    def test_botoes_exibidos_dependem_do_perfil_e_do_status(self):
        # admin pendente com entregador: Saiu para entrega + Cancelar
        self.client.force_login(self.adm)
        html = self.client.get(reverse('pedidos')).content.decode()
        self.assertIn('Saiu para entrega', html)
        self.assertIn('Cancelar pedido', html)
        # entregador: sem botão de cancelar
        self.client.force_login(self.ent)
        html = self.client.get(reverse('pedidos')).content.decode()
        self.assertIn('Saiu para entrega', html)
        self.assertNotIn('Cancelar pedido', html)
        # pedido encerrado: sem nenhuma ação
        Pedido.objects.filter(pk=self.pedido.pk).update(status='ENTREGUE')
        self.client.force_login(self.adm)
        html = self.client.get(reverse('pedidos')).content.decode()
        self.assertNotIn('Saiu para entrega', html)
        self.assertNotIn('Marcar como entregue', html)

    def test_csrf_e_exigido_na_atualizacao_de_status(self):
        from django.test import Client
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.adm)
        self.assertEqual(cliente.post(self.url, {'status': 'EM_ROTA'}).status_code, 403)
        self.assertEqual(self.status_de(self.pedido), 'PENDENTE')


class FluxoCompletoTests(PedidosBase):
    """Do cadastro do cliente até o acompanhamento da entrega concluída."""

    def test_fluxo_completo_cliente_administrador_entregador(self):
        from django.test import Client
        cliente_http, adm_http, ent_http = Client(), Client(), Client()

        # 1. cliente se cadastra e faz login
        dados = {'username': 'ana', 'nome': 'Ana Souza', 'email': 'ana@teste.com', 'contato': '(84) 98888-1111',
                 'password1': 'Xk9#vLm2qZ', 'password2': 'Xk9#vLm2qZ'}
        self.assertEqual(cliente_http.post(reverse('cadastro'), dados).status_code, 302)
        self.assertEqual(cliente_http.post(reverse('login'), {'email': 'ana@teste.com', 'senha': 'Xk9#vLm2qZ'}).status_code, 302)

        # 2. vê os produtos e faz o pedido
        self.assertContains(cliente_http.get(reverse('lista_produtos')), 'Botijão P13')
        resposta = cliente_http.post(reverse('pedidos'), {
            'endereco': 'Av. Principal, 500', 'forma_pagamento': 'DINHEIRO', 'troco_para': '300',
            f'qtd_{self.gas.id}': '1', f'qtd_{self.agua.id}': '2'}, follow=True)
        pedido = Pedido.objects.get()
        self.assertEqual(pedido.valor_total, Decimal('150.00'))
        self.assertContains(resposta, 'Pendente')

        # 3. administrador vê o pedido e atribui o entregador
        adm_http.post(reverse('login'), {'email': self.adm.email, 'senha': SENHA_TESTE})
        resposta = adm_http.get(reverse('pedidos'))
        self.assertContains(resposta, f'Pedido #{pedido.id}')
        self.assertContains(resposta, 'Ana Souza')
        adm_http.post(reverse('atribuir_entregador', args=[pedido.pk]), {'entregador': self.ent.pk})

        # 4. entregador vê o pedido atribuído e atualiza o status
        ent_http.post(reverse('login'), {'email': self.ent.email, 'senha': SENHA_TESTE})
        resposta = ent_http.get(reverse('pedidos'))
        self.assertContains(resposta, 'Av. Principal, 500')
        self.assertContains(resposta, 'Troco p/ R$ 300,00')
        ent_http.post(reverse('atualizar_status_pedido', args=[pedido.pk]), {'status': 'EM_ROTA'})

        # 5. cliente acompanha em cada etapa
        self.assertContains(cliente_http.get(reverse('pedidos')), 'Saiu para Entrega')
        ent_http.post(reverse('atualizar_status_pedido', args=[pedido.pk]), {'status': 'ENTREGUE'})
        resposta = cliente_http.get(reverse('pedidos'))
        self.assertContains(resposta, 'Entregue')
        self.assertContains(resposta, 'Carlos')            # nome do entregador responsável

        # 6. tudo persistido no banco
        pedido.refresh_from_db()
        self.assertEqual((pedido.status, pedido.entregador, pedido.cliente.username), ('ENTREGUE', self.ent, 'ana'))
        self.assertIsNotNone(pedido.atribuido_em)

    def test_usuario_com_pedidos_nao_pode_ser_excluido_acidentalmente(self):
        from django.db.models import ProtectedError
        self.criar_pedido()
        with self.assertRaises(ProtectedError):
            self.cliente.delete()
