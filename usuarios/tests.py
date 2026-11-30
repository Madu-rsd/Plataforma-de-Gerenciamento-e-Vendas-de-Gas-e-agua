from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Perfil
from .permissoes import tipo_usuario
from .testutils import SENHA_TESTE, criar_superusuario, criar_usuario

DADOS_CADASTRO = {
    'username': 'novo1', 'nome': 'Novo Um', 'email': 'Novo1@Teste.com',
    'contato': '(84) 98888-7777', 'password1': 'Xk9#vLm2qZ', 'password2': 'Xk9#vLm2qZ',
}


class CadastroTests(TestCase):
    def test_cadastro_valido_cria_usuario_e_perfil_de_cliente(self):
        resposta = self.client.post(reverse('cadastro'), DADOS_CADASTRO, follow=True)
        self.assertRedirects(resposta, reverse('login'))
        usuario = User.objects.get(username='novo1')
        self.assertEqual(usuario.first_name, 'Novo Um')
        self.assertEqual(usuario.email, 'novo1@teste.com')      # e-mail normalizado
        self.assertEqual(usuario.perfil.tipo, Perfil.CLIENTE)
        self.assertEqual(usuario.perfil.contato, '(84) 98888-7777')
        self.assertNotIn('Xk9#vLm2qZ', usuario.password)         # senha nunca é guardada em texto puro
        self.assertTrue(usuario.check_password('Xk9#vLm2qZ'))   # e sim como hash
        self.assertContains(resposta, 'Cadastro realizado com sucesso')

    def test_cadastro_nao_permite_autopromocao_por_campo_extra(self):
        self.client.post(reverse('cadastro'), dict(DADOS_CADASTRO, tipo='administrador'))
        self.assertEqual(User.objects.get(username='novo1').perfil.tipo, Perfil.CLIENTE)

    def test_cadastro_recusa_dados_invalidos_e_explica_o_erro(self):
        casos = {
            'senhas diferentes': {'password2': 'Outra#Senha99'},
            'senha curta': {'password1': 'Ab#1', 'password2': 'Ab#1'},
            'senha comum': {'password1': 'password123', 'password2': 'password123'},
            'senha numérica': {'password1': '83746251907', 'password2': '83746251907'},
            'username vazio': {'username': ''},
            'nome só com espaços': {'nome': '   '},
            'e-mail inválido': {'email': 'sem-arroba'},
            'contato vazio': {'contato': ''},
            'contato com letras': {'contato': 'abcdefghij'},
            'contato muito longo': {'contato': '1' * 21},
        }
        for nome, alteracao in casos.items():
            with self.subTest(nome):
                antes = User.objects.count()
                resposta = self.client.post(reverse('cadastro'), dict(DADOS_CADASTRO, **alteracao))
                self.assertEqual(resposta.status_code, 200)
                self.assertEqual(User.objects.count(), antes)
                self.assertContains(resposta, 'errorlist')

    def test_email_unico_ignorando_maiusculas(self):
        criar_usuario('existente', email='mesmo@teste.com')
        resposta = self.client.post(reverse('cadastro'), dict(DADOS_CADASTRO, email='MESMO@teste.com'))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'Este e-mail já está cadastrado.')
        self.assertFalse(User.objects.filter(username='novo1').exists())

    def test_banco_tambem_garante_email_unico(self):
        User.objects.create_user('a', 'dup@teste.com', SENHA_TESTE)
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user('b', 'DUP@teste.com', SENHA_TESTE)

    def test_banco_aceita_varios_usuarios_sem_email(self):
        User.objects.create_user('s1', '', SENHA_TESTE)
        User.objects.create_user('s2', '', SENHA_TESTE)
        self.assertEqual(User.objects.filter(email='').count(), 2)


class LoginLogoutTests(TestCase):
    def setUp(self):
        cache.clear()
        self.usuarios = {
            Perfil.CLIENTE: criar_usuario('cliente1', Perfil.CLIENTE),
            Perfil.ENTREGADOR: criar_usuario('entregador1', Perfil.ENTREGADOR),
            Perfil.ADMINISTRADOR: criar_usuario('adm1', Perfil.ADMINISTRADOR),
        }

    def entrar(self, email, senha=SENHA_TESTE, **extra):
        return self.client.post(reverse('login'), {'email': email, 'senha': senha, **extra})

    def test_login_dos_tres_perfis_cria_sessao_e_mostra_a_area_correta(self):
        esperado = {
            Perfil.CLIENTE: 'Fazer Novo Pedido',
            Perfil.ENTREGADOR: 'Ver Minhas Entregas',
            Perfil.ADMINISTRADOR: 'Gerenciar Todos os Pedidos',
        }
        for tipo, usuario in self.usuarios.items():
            with self.subTest(tipo):
                self.client.logout()
                resposta = self.entrar(usuario.email)
                self.assertRedirects(resposta, reverse('painel_usuario'), fetch_redirect_response=False)
                self.assertEqual(int(self.client.session['_auth_user_id']), usuario.pk)
                self.assertContains(self.client.get(reverse('tela_inicial')), esperado[tipo])

    def test_login_aceita_email_em_maiusculas(self):
        resposta = self.entrar(self.usuarios[Perfil.CLIENTE].email.upper())
        self.assertEqual(resposta.status_code, 302)

    def test_login_invalido_nao_cria_sessao(self):
        for email, senha in [('cliente1@teste.com', 'errada'), ('naoexiste@teste.com', SENHA_TESTE), ('', '')]:
            with self.subTest(email=email):
                resposta = self.entrar(email, senha)
                self.assertContains(resposta, 'E-mail ou senha inválidos.')
                self.assertNotIn('_auth_user_id', self.client.session)

    def test_usuario_desativado_nao_consegue_entrar(self):
        usuario = self.usuarios[Perfil.CLIENTE]
        usuario.is_active = False
        usuario.save()
        self.assertContains(self.entrar(usuario.email), 'E-mail ou senha inválidos.')

    def test_next_interno_e_respeitado(self):
        resposta = self.entrar('cliente1@teste.com', next=reverse('pedidos'))
        self.assertRedirects(resposta, reverse('pedidos'), fetch_redirect_response=False)

    def test_next_externo_e_ignorado(self):
        for destino in ['https://evil.example.com/', '//evil.example.com', 'javascript:alert(1)']:
            with self.subTest(destino):
                self.client.logout()
                resposta = self.entrar('cliente1@teste.com', next=destino)
                self.assertRedirects(resposta, reverse('painel_usuario'), fetch_redirect_response=False)

    def test_pagina_protegida_redireciona_para_login_com_next(self):
        resposta = self.client.get(reverse('pedidos'))
        self.assertRedirects(resposta, f"{reverse('login')}?next={reverse('pedidos')}")

    def test_logout_exige_post(self):
        self.client.force_login(self.usuarios[Perfil.CLIENTE])
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)        # continua logado

    def test_logout_post_encerra_a_sessao(self):
        self.client.force_login(self.usuarios[Perfil.CLIENTE])
        resposta = self.client.post(reverse('logout'))
        self.assertRedirects(resposta, reverse('login'))
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(self.client.get(reverse('tela_inicial')).status_code, 302)

    def test_logout_exige_token_csrf(self):
        from django.test import Client
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.usuarios[Perfil.CLIENTE])
        self.assertEqual(cliente.post(reverse('logout')).status_code, 403)

    def test_login_exige_token_csrf(self):
        from django.test import Client
        cliente = Client(enforce_csrf_checks=True)
        resposta = cliente.post(reverse('login'), {'email': 'cliente1@teste.com', 'senha': SENHA_TESTE})
        self.assertEqual(resposta.status_code, 403)

    def test_usuario_logado_em_login_e_cadastro_vai_para_o_painel(self):
        self.client.force_login(self.usuarios[Perfil.CLIENTE])
        for nome in ('login', 'cadastro'):
            self.assertEqual(self.client.get(reverse(nome)).status_code, 302)

    @override_settings(LOGIN_MAX_TENTATIVAS=3)
    def test_bloqueio_apos_tentativas_excessivas(self):
        for _ in range(3):
            self.entrar('cliente1@teste.com', 'errada')
        resposta = self.entrar('cliente1@teste.com', SENHA_TESTE)    # senha CORRETA, mas bloqueado
        self.assertEqual(resposta.status_code, 429)
        self.assertContains(resposta, 'Muitas tentativas', status_code=429)
        self.assertNotIn('_auth_user_id', self.client.session)

    @override_settings(LOGIN_MAX_TENTATIVAS=3)
    def test_bloqueio_nao_afeta_outro_email_e_sucesso_zera_contador(self):
        for _ in range(2):
            self.entrar('cliente1@teste.com', 'errada')
        self.assertEqual(self.entrar('cliente1@teste.com').status_code, 302)   # sucesso zera
        self.client.logout()
        for _ in range(2):
            self.entrar('cliente1@teste.com', 'errada')
        self.assertEqual(self.entrar('cliente1@teste.com').status_code, 302)   # ainda liberado
        self.client.logout()
        for _ in range(3):
            self.entrar('adm1@teste.com', 'errada')
        self.assertEqual(self.entrar('entregador1@teste.com').status_code, 302)  # outro e-mail livre


class ProtecaoDeRotasTests(TestCase):
    """Usuário anônimo nunca acessa páginas restritas nem executa ações."""

    def setUp(self):
        self.produto_id = 1

    def test_paginas_restritas_redirecionam_para_o_login(self):
        for nome in ['tela_inicial', 'painel_usuario', 'pedidos', 'lista_pedidos',
                     'gerenciar_usuarios', 'usuario_novo']:
            with self.subTest(nome):
                resposta = self.client.get(reverse(nome))
                self.assertEqual(resposta.status_code, 302)
                self.assertIn(reverse('login'), resposta['Location'])

    def test_acoes_por_post_redirecionam_para_o_login(self):
        for nome, args in [('cadastrar_produto', []), ('editar_produto', [1]), ('excluir_produto', [1]),
                           ('atualizar_status_pedido', [1]), ('atribuir_entregador', [1]),
                           ('usuario_editar', [1]), ('usuario_alternar_ativo', [1])]:
            with self.subTest(nome):
                resposta = self.client.post(reverse(nome, args=args), {})
                self.assertEqual(resposta.status_code, 302)
                self.assertIn(reverse('login'), resposta['Location'])

    def test_paginas_publicas_abrem(self):
        for nome in ['login', 'cadastro', 'lista_produtos', 'contato']:
            with self.subTest(nome):
                self.assertEqual(self.client.get(reverse(nome)).status_code, 200)

    def test_admin_do_django_exige_login_de_staff(self):
        self.assertEqual(self.client.get('/admin/').status_code, 302)
        self.client.force_login(criar_usuario('cli', Perfil.CLIENTE))
        self.assertEqual(self.client.get('/admin/').status_code, 302)


class PerfilETipoTests(TestCase):
    def test_superusuario_recebe_perfil_de_administrador(self):
        super_ = criar_superusuario()
        self.assertEqual(super_.perfil.tipo, Perfil.ADMINISTRADOR)

    def test_usuario_comum_recebe_perfil_de_cliente(self):
        self.assertEqual(User.objects.create_user('x', 'x@t.com', SENHA_TESTE).perfil.tipo, Perfil.CLIENTE)

    def test_superusuario_e_sempre_administrador_mesmo_sem_perfil(self):
        super_ = criar_superusuario()
        Perfil.objects.filter(usuario=super_).delete()
        super_ = User.objects.get(pk=super_.pk)
        self.assertEqual(tipo_usuario(super_), Perfil.ADMINISTRADOR)
        self.client.force_login(super_)
        resposta = self.client.get(reverse('tela_inicial'))
        self.assertContains(resposta, 'Gerenciar Todos os Pedidos')      # cabeçalho não fica vazio

    def test_usuario_sem_perfil_e_tratado_como_cliente(self):
        usuario = criar_usuario('semperfil')
        Perfil.objects.filter(usuario=usuario).delete()
        self.assertEqual(tipo_usuario(User.objects.get(pk=usuario.pk)), Perfil.CLIENTE)

    def test_dashboard_nao_mostra_ferramentas_admin_para_cliente(self):
        self.client.force_login(criar_usuario('cli', Perfil.CLIENTE))
        resposta = self.client.get(reverse('tela_inicial'))
        self.assertNotContains(resposta, 'Ferramentas de Administração')
        self.assertNotContains(resposta, reverse('gerenciar_usuarios'))


class GerenciarUsuariosTests(TestCase):
    def setUp(self):
        self.adm = criar_usuario('adm', Perfil.ADMINISTRADOR)
        self.cliente = criar_usuario('cli', Perfil.CLIENTE)
        self.entregador = criar_usuario('ent', Perfil.ENTREGADOR)
        self.super_ = criar_superusuario()

    def test_somente_administrador_acessa(self):
        for usuario in (self.cliente, self.entregador):
            self.client.force_login(usuario)
            for nome in ('gerenciar_usuarios', 'usuario_novo'):
                with self.subTest(f'{usuario.username} {nome}'):
                    self.assertEqual(self.client.get(reverse(nome)).status_code, 403)
        self.client.force_login(self.adm)
        self.assertEqual(self.client.get(reverse('gerenciar_usuarios')).status_code, 200)

    def test_administrador_lista_todos_os_usuarios(self):
        self.client.force_login(self.adm)
        resposta = self.client.get(reverse('gerenciar_usuarios'))
        for u in (self.cliente, self.entregador, self.adm):
            self.assertContains(resposta, f'@{u.username}')

    def test_filtro_por_tipo(self):
        self.client.force_login(self.adm)
        resposta = self.client.get(reverse('gerenciar_usuarios') + '?tipo=entregador')
        self.assertContains(resposta, '@ent')
        self.assertNotContains(resposta, '@cli')

    def test_administrador_cria_entregador_que_consegue_entrar(self):
        self.client.force_login(self.adm)
        dados = {'username': 'novoent', 'nome': 'Novo Entregador', 'email': 'novoent@t.com',
                 'contato': '(84) 97777-6666', 'tipo': 'entregador',
                 'password1': 'Xk9#vLm2qZ', 'password2': 'Xk9#vLm2qZ'}
        resposta = self.client.post(reverse('usuario_novo'), dados)
        self.assertRedirects(resposta, reverse('gerenciar_usuarios'))
        novo = User.objects.get(username='novoent')
        self.assertEqual(novo.perfil.tipo, Perfil.ENTREGADOR)
        self.client.logout()
        resposta = self.client.post(reverse('login'), {'email': 'novoent@t.com', 'senha': 'Xk9#vLm2qZ'})
        self.assertEqual(resposta.status_code, 302)

    def test_criacao_recusa_email_duplicado_e_tipo_invalido(self):
        self.client.force_login(self.adm)
        base = {'username': 'x1', 'nome': 'X', 'email': 'x1@t.com', 'contato': '(84) 97777-6666',
                'tipo': 'entregador', 'password1': 'Xk9#vLm2qZ', 'password2': 'Xk9#vLm2qZ'}
        for alteracao in ({'email': 'ent@teste.com'}, {'tipo': 'dono'}):
            with self.subTest(alteracao):
                resposta = self.client.post(reverse('usuario_novo'), {**base, **alteracao})
                self.assertEqual(resposta.status_code, 200)
                self.assertFalse(User.objects.filter(username='x1').exists())

    def test_edicao_altera_dados_e_tipo(self):
        self.client.force_login(self.adm)
        dados = {'nome': 'Cliente Editado', 'email': 'editado@t.com', 'contato': '(84) 96666-5555', 'tipo': 'entregador'}
        resposta = self.client.post(reverse('usuario_editar', args=[self.cliente.pk]), dados)
        self.assertRedirects(resposta, reverse('gerenciar_usuarios'))
        self.cliente.refresh_from_db()
        self.assertEqual((self.cliente.first_name, self.cliente.email), ('Cliente Editado', 'editado@t.com'))
        self.assertEqual(self.cliente.perfil.tipo, Perfil.ENTREGADOR)

    def test_edicao_recusa_email_de_outro_usuario_mas_aceita_o_proprio(self):
        self.client.force_login(self.adm)
        url = reverse('usuario_editar', args=[self.cliente.pk])
        base = {'nome': 'Cli', 'contato': '(84) 96666-5555', 'tipo': 'cliente'}
        self.assertEqual(self.client.post(url, {**base, 'email': 'ent@teste.com'}).status_code, 200)
        self.assertEqual(self.client.post(url, {**base, 'email': self.cliente.email}).status_code, 302)

    def test_administrador_nao_remove_o_proprio_acesso(self):
        self.client.force_login(self.adm)
        dados = {'nome': 'Adm', 'email': self.adm.email, 'contato': '(84) 96666-5555', 'tipo': 'cliente'}
        resposta = self.client.post(reverse('usuario_editar', args=[self.adm.pk]), dados)
        self.assertEqual(resposta.status_code, 200)
        self.adm.perfil.refresh_from_db()
        self.assertEqual(self.adm.perfil.tipo, Perfil.ADMINISTRADOR)

    def test_desativar_e_reativar_usuario(self):
        self.client.force_login(self.adm)
        url = reverse('usuario_alternar_ativo', args=[self.cliente.pk])
        self.client.post(url)
        self.cliente.refresh_from_db()
        self.assertFalse(self.cliente.is_active)
        self.client.post(url)
        self.cliente.refresh_from_db()
        self.assertTrue(self.cliente.is_active)

    def test_nao_desativa_a_si_mesmo_nem_superusuario(self):
        self.client.force_login(self.adm)
        self.client.post(reverse('usuario_alternar_ativo', args=[self.adm.pk]))
        self.client.post(reverse('usuario_alternar_ativo', args=[self.super_.pk]))
        self.adm.refresh_from_db(); self.super_.refresh_from_db()
        self.assertTrue(self.adm.is_active)
        self.assertTrue(self.super_.is_active)

    def test_administrador_comum_nao_edita_superusuario(self):
        self.client.force_login(self.adm)
        dados = {'nome': 'Hack', 'email': 'hack@t.com', 'contato': '(84) 96666-5555', 'tipo': 'cliente'}
        self.client.post(reverse('usuario_editar', args=[self.super_.pk]), dados)
        self.super_.refresh_from_db()
        self.assertNotEqual(self.super_.email, 'hack@t.com')

    def test_cliente_e_entregador_nao_alteram_usuarios_por_post_direto(self):
        for usuario in (self.cliente, self.entregador):
            self.client.force_login(usuario)
            with self.subTest(usuario.username):
                self.assertEqual(self.client.post(reverse('usuario_alternar_ativo', args=[self.adm.pk])).status_code, 403)
                dados = {'nome': 'X', 'email': 'x@t.com', 'contato': '(84) 96666-5555', 'tipo': 'administrador'}
                self.assertEqual(self.client.post(reverse('usuario_editar', args=[usuario.pk]), dados).status_code, 403)
        self.adm.refresh_from_db(); self.cliente.refresh_from_db()
        self.assertTrue(self.adm.is_active)
        self.assertEqual(self.cliente.perfil.tipo, Perfil.CLIENTE)

    def test_alternar_ativo_exige_post(self):
        self.client.force_login(self.adm)
        self.assertEqual(self.client.get(reverse('usuario_alternar_ativo', args=[self.cliente.pk])).status_code, 405)
