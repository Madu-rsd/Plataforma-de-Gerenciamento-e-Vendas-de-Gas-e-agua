from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from usuarios.models import Perfil
from usuarios.testutils import criar_superusuario, criar_usuario

from .models import Produto


class ProdutosBase(TestCase):
    def setUp(self):
        self.adm = criar_usuario('adm', Perfil.ADMINISTRADOR)
        self.cliente = criar_usuario('cli', Perfil.CLIENTE)
        self.entregador = criar_usuario('ent', Perfil.ENTREGADOR)
        self.produto = Produto.objects.create(nome='Botijão P13', descricao='Gás', preco=Decimal('120.00'))

    def mensagens(self, resposta):
        return [str(m) for m in resposta.context['messages']]


class CatalogoPublicoTests(ProdutosBase):
    def test_anonimo_ve_o_catalogo_sem_ferramentas_de_admin(self):
        resposta = self.client.get(reverse('lista_produtos'))
        self.assertContains(resposta, 'Botijão P13')
        self.assertContains(resposta, 'R$ 120,00')
        self.assertNotContains(resposta, 'Gerenciamento de Produtos')

    def test_produto_inativo_nao_aparece(self):
        Produto.objects.create(nome='Produto Oculto', preco=Decimal('10.00'), ativo=False)
        self.assertNotContains(self.client.get(reverse('lista_produtos')), 'Produto Oculto')

    def test_nome_e_descricao_sao_escapados_contra_xss(self):
        Produto.objects.create(nome='<script>alert(1)</script>', descricao='<img src=x onerror=alert(2)>', preco=Decimal('5.00'))
        html = self.client.get(reverse('lista_produtos')).content.decode()
        self.assertNotIn('<script>alert(1)</script>', html)
        self.assertNotIn('<img src=x onerror', html)

    def test_painel_de_gerenciamento_so_aparece_para_administrador(self):
        for usuario, deve_ver in [(self.adm, True), (self.cliente, False), (self.entregador, False)]:
            with self.subTest(usuario.username):
                self.client.force_login(usuario)
                resposta = self.client.get(reverse('lista_produtos'))
                self.assertEqual('Gerenciamento de Produtos' in resposta.content.decode(), deve_ver)


class PermissoesDeProdutoTests(ProdutosBase):
    """Cliente e entregador não alteram produtos nem por requisição direta."""

    def test_cliente_e_entregador_recebem_403_e_nada_muda(self):
        for usuario in (self.cliente, self.entregador):
            self.client.force_login(usuario)
            with self.subTest(usuario.username):
                total = Produto.objects.count()
                r1 = self.client.post(reverse('cadastrar_produto'), {'nome': 'Hack', 'preco': '1'})
                r2 = self.client.post(reverse('editar_produto', args=[self.produto.pk]), {'nome': 'Hack', 'preco': '0.01'})
                r3 = self.client.post(reverse('excluir_produto', args=[self.produto.pk]))
                self.assertEqual([r1.status_code, r2.status_code, r3.status_code], [403, 403, 403])
                self.assertEqual(Produto.objects.count(), total)
                self.produto.refresh_from_db()
                self.assertEqual((self.produto.nome, self.produto.preco, self.produto.ativo),
                                 ('Botijão P13', Decimal('120.00'), True))

    def test_metodo_get_nao_executa_acoes(self):
        self.client.force_login(self.adm)
        for nome, args in [('cadastrar_produto', []), ('editar_produto', [self.produto.pk]), ('excluir_produto', [self.produto.pk])]:
            with self.subTest(nome):
                self.assertEqual(self.client.get(reverse(nome, args=args)).status_code, 405)
        self.produto.refresh_from_db()
        self.assertTrue(self.produto.ativo)


class CrudDeProdutosTests(ProdutosBase):
    def executar_crud(self, usuario):
        self.client.force_login(usuario)
        # CREATE (aceita vírgula decimal)
        self.client.post(reverse('cadastrar_produto'), {'nome': 'Água 20L', 'descricao': 'Galão', 'preco': '12,50'})
        produto = Produto.objects.get(nome='Água 20L')
        self.assertEqual((produto.descricao, produto.preco, produto.ativo), ('Galão', Decimal('12.50'), True))
        # READ
        self.assertContains(self.client.get(reverse('lista_produtos')), 'Água 20L')
        # UPDATE
        self.client.post(reverse('editar_produto', args=[produto.pk]),
                         {'nome': 'Água 20L Premium', 'descricao': 'Novo', 'preco': '15.00'})
        produto.refresh_from_db()
        self.assertEqual((produto.nome, produto.descricao, produto.preco), ('Água 20L Premium', 'Novo', Decimal('15.00')))
        # DELETE (exclusão lógica: registro permanece para preservar o histórico de pedidos)
        self.client.post(reverse('excluir_produto', args=[produto.pk]))
        produto.refresh_from_db()
        self.assertFalse(produto.ativo)
        self.assertNotContains(self.client.get(reverse('lista_produtos')), 'Água 20L Premium')

    def test_crud_completo_como_administrador(self):
        self.executar_crud(self.adm)

    def test_crud_completo_como_superusuario(self):
        self.executar_crud(criar_superusuario())

    def test_dados_persistem_para_nova_sessao(self):
        self.client.force_login(self.adm)
        self.client.post(reverse('cadastrar_produto'), {'nome': 'Persistente', 'preco': '9.90'})
        self.client.logout()
        self.assertContains(self.client.get(reverse('lista_produtos')), 'Persistente')

    def test_mensagens_de_sucesso_sao_exibidas(self):
        self.client.force_login(self.adm)
        resposta = self.client.post(reverse('cadastrar_produto'), {'nome': 'Novo', 'preco': '9'}, follow=True)
        self.assertContains(resposta, 'Produto cadastrado com sucesso!')

    def test_editar_ou_excluir_inexistente_ou_inativo_retorna_404(self):
        self.client.force_login(self.adm)
        self.produto.ativo = False
        self.produto.save()
        for nome in ('editar_produto', 'excluir_produto'):
            for pk in (99999, self.produto.pk):
                with self.subTest(f'{nome} pk={pk}'):
                    self.assertEqual(self.client.post(reverse(nome, args=[pk]), {'nome': 'x', 'preco': '1'}).status_code, 404)


class ValidacaoDeProdutoTests(ProdutosBase):
    CASOS_INVALIDOS = {
        'nome vazio': {'nome': '', 'preco': '5.00'},
        'nome só com espaços': {'nome': '    ', 'preco': '5.00'},
        'nome acima de 100 caracteres': {'nome': 'N' * 101, 'preco': '5.00'},
        'preço zero': {'nome': 'X', 'preco': '0'},
        'preço negativo': {'nome': 'X', 'preco': '-5'},
        'preço texto': {'nome': 'X', 'preco': 'abc'},
        'preço vazio': {'nome': 'X', 'preco': ''},
        'preço NaN': {'nome': 'X', 'preco': 'NaN'},
        'preço Infinity': {'nome': 'X', 'preco': 'Infinity'},
        'preço -Infinity': {'nome': 'X', 'preco': '-Infinity'},
        'preço acima do limite': {'nome': 'X', 'preco': '100000'},
        'preço 1e12': {'nome': 'X', 'preco': '1000000000000'},
        'preço com 3 casas decimais': {'nome': 'X', 'preco': '1.999'},
        'preço com separador de milhar': {'nome': 'X', 'preco': '1.234,56'},
    }

    def test_cadastro_recusa_valores_invalidos_com_mensagem_clara(self):
        self.client.force_login(self.adm)
        for nome, dados in self.CASOS_INVALIDOS.items():
            with self.subTest(nome):
                antes = Produto.objects.count()
                resposta = self.client.post(reverse('cadastrar_produto'), dados, follow=True)
                self.assertEqual(resposta.status_code, 200)
                self.assertEqual(Produto.objects.count(), antes)
                self.assertTrue(any('Não foi possível cadastrar' in m for m in self.mensagens(resposta)), nome)

    def test_edicao_recusa_valores_invalidos_e_mantem_dados_antigos(self):
        self.client.force_login(self.adm)
        for nome, dados in self.CASOS_INVALIDOS.items():
            with self.subTest(nome):
                resposta = self.client.post(reverse('editar_produto', args=[self.produto.pk]), dados, follow=True)
                self.assertEqual(resposta.status_code, 200)
                self.produto.refresh_from_db()
                self.assertEqual((self.produto.nome, self.produto.preco), ('Botijão P13', Decimal('120.00')))
                self.assertTrue(any('Não foi possível salvar a edição' in m for m in self.mensagens(resposta)), nome)

    def test_catalogo_continua_funcionando_depois_de_tentativas_extremas(self):
        self.client.force_login(self.adm)
        for dados in self.CASOS_INVALIDOS.values():
            self.client.post(reverse('cadastrar_produto'), dados)
        self.assertEqual(self.client.get(reverse('lista_produtos')).status_code, 200)

    def test_valores_limite_validos_sao_aceitos(self):
        self.client.force_login(self.adm)
        self.client.post(reverse('cadastrar_produto'), {'nome': 'Mínimo', 'preco': '0.01'})
        self.client.post(reverse('cadastrar_produto'), {'nome': 'N' * 100, 'preco': '99999.99'})
        self.assertEqual(Produto.objects.get(nome='Mínimo').preco, Decimal('0.01'))
        self.assertEqual(Produto.objects.get(preco=Decimal('99999.99')).nome, 'N' * 100)

    def test_edicao_sem_campo_nome_mantem_o_nome_atual(self):
        self.client.force_login(self.adm)
        self.client.post(reverse('editar_produto', args=[self.produto.pk]), {'preco': '130.00'})
        self.produto.refresh_from_db()
        self.assertEqual((self.produto.nome, self.produto.preco), ('Botijão P13', Decimal('130.00')))

    def test_modelo_valida_preco_com_full_clean(self):
        for preco in (Decimal('0'), Decimal('-1'), Decimal('100000')):
            with self.subTest(preco):
                with self.assertRaises(ValidationError):
                    Produto(nome='X', preco=preco).full_clean()
