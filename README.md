# Fernando Água e Gás — Plataforma de Gerenciamento e Vendas de Gás e Água

## Sobre o projeto

O **Fernando Água e Gás** é uma plataforma web para o gerenciamento e a venda de água e gás. Clientes visualizam o catálogo, fazem pedidos e acompanham a entrega; o administrador gerencia produtos, pedidos, usuários e atribui entregadores; os entregadores veem apenas as entregas atribuídas a eles e atualizam o status.

Projeto desenvolvido como atividade acadêmica do curso Técnico em Informática do Instituto Federal de Educação, Ciência e Tecnologia do Rio Grande do Norte (IFRN).

## Perfis de usuário

| Perfil | O que pode fazer |
|---|---|
| **Cliente** | Cadastrar-se, entrar, ver o catálogo, fazer pedidos (endereço, pagamento em PIX/cartão/dinheiro com troco) e acompanhar o status dos **seus** pedidos. |
| **Entregador** | Ver **somente** os pedidos atribuídos a ele (endereço, itens, forma de pagamento e contato do cliente) e marcar "Saiu para entrega" e "Entregue". |
| **Administrador** | Cadastrar, editar e excluir produtos; ver todos os pedidos (com filtros); atribuir/alterar o entregador de cada pedido; cancelar pedidos; criar, editar e desativar usuários (clientes, entregadores e administradores) na tela **Usuários**. |

As permissões são verificadas **no back-end** (não apenas escondendo botões): cliente e entregador recebem erro 403 se tentarem acessar rotas administrativas diretamente pelo endereço.

### Fluxo de um pedido

1. O cliente faz login, escolhe os produtos e informa o endereço e o pagamento. O total é calculado no servidor.
2. O pedido nasce como **Pendente**.
3. O administrador atribui um entregador.
4. O entregador marca **Saiu para entrega** e depois **Entregue** (o administrador também pode cancelar).
5. O cliente acompanha cada mudança em **Meus Pedidos**.

Transições permitidas: Pendente → Saiu para entrega → Entregue; Pendente/Saiu para entrega → Cancelado. Pedidos entregues ou cancelados não mudam mais, e um pedido só sai para entrega se tiver entregador.

## Tecnologias

- **Python** e **Django** (views, templates, ORM, migrações, autenticação por sessão)
- **SQLite** (banco local)
- **HTML5**, **CSS3** e **JavaScript** (sem bibliotecas externas)
- **python-dotenv** (leitura do arquivo `.env`)

## Pré-requisitos

- Python 3.12 ou superior e `pip`
- Git
- Navegador atualizado

```bash
python --version
pip --version
git --version
```

No Windows, se `python` não funcionar, use `py`.

## Como executar o projeto

### 1. Clone o repositório

```bash
git clone https://github.com/Madu-rsd/Plataforma-de-Gerenciamento-e-Vendas-de-Gas-e-agua.git
cd Plataforma-de-Gerenciamento-e-Vendas-de-Gas-e-agua
```

### 2. Crie e ative o ambiente virtual

```bash
python -m venv venv
```

- Windows (Prompt de Comando): `venv\Scripts\activate`
- Windows (PowerShell): `.\venv\Scripts\Activate.ps1`
- Linux/Mac: `source venv/bin/activate`

### 3. Instale as dependências

```bash
pip install -r requirements.txt
```

### 4. Configure o arquivo `.env`

```bash
cp .env.example .env        # Windows: copy .env.example .env
```

Gere uma chave secreta e cole em `SECRET_KEY=` (sem aspas):

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Mantenha `DEBUG=True` para uso local. O arquivo `.env` **não** vai para o GitHub.

> Sem `SECRET_KEY`, o projeto só inicia com `DEBUG=True` (usa uma chave temporária). Com `DEBUG=False` ele se recusa a iniciar sem a chave e sem `ALLOWED_HOSTS`.

### 5. Crie o banco de dados e carregue os produtos

```bash
python manage.py migrate
python manage.py loaddata produtos_iniciais
```

O segundo comando cadastra os produtos do catálogo (Botijão P13 R$ 120,00, P45 R$ 335,00, Garrafão 10L R$ 11,00 e 20L R$ 15,00). Use-o somente em um banco sem produtos.

### 6. Crie o primeiro administrador

```bash
python manage.py createsuperuser
```

Informe usuário, **e-mail** (o login é feito por e-mail) e senha. Todo superusuário é administrador da plataforma. Depois de entrar, use a tela **Usuários** para criar entregadores e outros administradores — clientes se cadastram sozinhos em `/cadastro/`.

### 7. Rode o servidor

```bash
python manage.py runserver
```

Acesse http://localhost:8000/. O painel interno do Django (`/admin/`) existe, mas a administração do dia a dia é feita pelas telas da própria plataforma.

## Testes automatizados

```bash
python manage.py test
```

Os testes cobrem cadastro, login/logout (inclusive bloqueio por tentativas excessivas e `next` seguro), permissões dos três perfis, proteção de rotas, CRUD de produtos, criação de pedidos, validações de valores extremos, atribuição de entregadores, transições de status, persistência e o fluxo completo cliente → administrador → entregador.

Verificações adicionais úteis antes de entregar:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
```

## Segurança

- Senhas guardadas com hash; proteção CSRF em todos os formulários (inclusive logout, que só aceita POST).
- Validação de dados no servidor (formulários e modelos); consultas feitas pelo ORM (sem SQL montado à mão).
- E-mail único (validado no formulário e por índice no banco).
- Limite de tentativas de login (5 por IP/e-mail, bloqueio de 15 minutos).
- Autorização por perfil em todas as ações; entregadores só acessam pedidos atribuídos a eles.
- Segredos somente no `.env` (ignorado pelo Git). Em produção, use `DEBUG=False`, defina `ALLOWED_HOSTS` e use HTTPS.

## Estrutura do projeto

```text
.
├── manage.py
├── requirements.txt
├── .env.example            # modelo de variáveis de ambiente (sem segredos)
├── .gitignore
├── setup/                  # configurações do projeto (settings, urls, wsgi/asgi)
├── usuarios/               # login, cadastro, perfis, permissões, gestão de usuários
├── produtos/               # catálogo e CRUD de produtos (+ fixtures/produtos_iniciais.json)
├── pedidos/                # pedidos, itens, atribuição de entregador e status
├── Templates/              # base.html e templates das páginas (herdam de base.html)
└── static/
    ├── css/style.css       # estilos de todas as páginas (responsivo)
    └── js/pedidos.js       # interações da tela de pedidos
```

## Entrega pelo GitHub

1. Confirme que `.env`, `db.sqlite3` e `venv/` **não** aparecem em `git status` (estão no `.gitignore`).
2. Rode `python manage.py test` e confira que tudo passa.
3. Envie o código: `git add . && git commit -m "Versão final" && git push`.
4. Crie a tag da versão estável e envie-a:

```bash
git tag -a v1.0.0 -m "Versão 1.0.0 - entrega final"
git push origin v1.0.0
```

## Integrantes

- Maria Clara Pinheiro Alves
- Anny Gabriele Militão de Paulo
- Maria Eduarda Rosendo de Paulo

## Instituição

Instituto Federal de Educação, Ciência e Tecnologia do Rio Grande do Norte (IFRN) — Curso Técnico em Informática.
