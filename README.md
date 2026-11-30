# Fernando Água e Gás — Plataforma de Gerenciamento e Vendas de Gás e Água

## Sobre o projeto

O **Fernando Água e Gás** é um projeto de desenvolvimento de uma plataforma web voltada para o gerenciamento e a comercialização de água e gás. A aplicação facilita a visualização dos produtos disponíveis, a realização de pedidos pelos clientes, a atribuição das entregas aos entregadores e o gerenciamento das atividades do estabelecimento.

O projeto foi desenvolvido como atividade acadêmica do curso Técnico em Informática do Instituto Federal de Educação, Ciência e Tecnologia do Rio Grande do Norte (IFRN).

## Objetivo

Desenvolver uma plataforma web que facilite o processo de compra de água e gás, oferecendo uma interface organizada para os clientes, para os entregadores e recursos que auxiliem no gerenciamento comercial do estabelecimento.

## Tipos de usuário

A plataforma possui três perfis de acesso, e cada um enxerga somente o que lhe pertence:

| **Perfil** | **O que pode fazer** |
|---|---|
| **Cliente** | Cadastrar-se, fazer login, ver o catálogo, realizar pedidos e acompanhar o status dos seus próprios pedidos. |
| **Entregador** | Ver somente os pedidos atribuídos a ele (endereço, itens, forma de pagamento e contato do cliente) e atualizar o status da entrega. |
| **Administrador** | Gerenciar produtos, ver todos os pedidos, atribuir entregadores, cancelar pedidos e gerenciar os usuários do sistema. |

As permissões são verificadas no servidor, e não apenas escondendo botões na tela. Se um cliente tentar abrir uma página de administrador digitando o endereço no navegador, o acesso é negado.

## Funcionalidades

### Funcionalidades implementadas

### 1. Barra de navegação e rodapé

- Identificação do estabelecimento pelo nome Fernando Água e Gás.
- Menu de navegação que muda de acordo com o perfil do usuário (Início, Meus Pedidos, Produtos, Usuários e Contato).
- Botão de acesso à página de login e botão Sair.
- Menu adaptado para computadores, tablets e celulares.
- Rodapé com informações de direitos reservados e contato.

### 2. Cadastro, login e controle de acesso

- Cadastro de clientes com validação dos dados (e-mail único, senha segura e telefone válido).
- Login por e-mail e senha, com mensagem para dados inválidos.
- Bloqueio temporário após várias tentativas de login incorretas.
- Logout seguro.
- Páginas restritas protegidas: quem não está logado é levado para a tela de login.

### 3. Tela inicial (Home)

- Mensagem de boas-vindas com o nome do usuário.
- Botão principal e atalhos diferentes para cada perfil.
- Seção informativa sobre os serviços e as entregas realizadas na cidade.

### 4. Catálogo de produtos

A página apresenta os produtos comercializados pelo estabelecimento, organizados em cards com seus respectivos nomes e preços.

| **Produto** | **Preço** |
|---|---|
| Recarga GLP Botijão 13kg (P13) | R$ 110,00 |
| GLP Botijão 13kg + Vasilhame | R$ 290,00 |
| Água Mineral 20 Litros | R$ 7,00 |
| Água Mineral 20 Litros + Vasilhame | R$ 25,00 |

O administrador cadastra, edita e exclui produtos diretamente nessa página.

### 5. Realização de pedidos

- Seleção dos produtos e das quantidades.
- Cálculo do valor total feito pelo servidor.
- Endereço de entrega e forma de pagamento (PIX, cartão ou dinheiro, com opção de troco).
- Validação de endereço, quantidades, forma de pagamento e valores.

### 6. Acompanhamento e entrega dos pedidos

- O cliente acompanha o status do pedido: Pendente, Saiu para Entrega, Entregue ou Cancelado.
- O administrador vê todos os pedidos, filtra por status e por entregador e atribui o entregador responsável.
- O entregador vê apenas as entregas atribuídas a ele e atualiza o status.
- Transições coerentes: um pedido só sai para entrega se tiver entregador, e pedidos entregues ou cancelados não podem mais ser alterados.

### 7. Gerenciamento de usuários

- Tela exclusiva do administrador para listar, criar, editar e desativar usuários.
- É por essa tela que o administrador cadastra os entregadores.

### Fluxo de um pedido

1. O cliente faz login, escolhe os produtos e finaliza o pedido.
2. O pedido é registrado como **Pendente**.
3. O administrador atribui um entregador.
4. O entregador marca **Saiu para Entrega** e depois **Entregue**.
5. O cliente acompanha cada mudança em **Meus Pedidos**.

## Tecnologias utilizadas

- **HTML5:** estruturação das páginas web.
- **CSS3:** estilização e organização visual da interface, com layout responsivo.
- **JavaScript:** interações da tela de pedidos (quantidades, total e forma de pagamento).
- **Python:** linguagem utilizada no desenvolvimento da aplicação.
- **Django:** framework utilizado para o desenvolvimento web.
- **SQLite:** banco de dados local.
- **python-dotenv:** leitura das configurações do arquivo `.env`.

## Pré-requisitos

Para instalar e executar o projeto localmente, é necessário possuir:

- Python instalado (versão 3.12 ou superior).
- pip, gerenciador de pacotes do Python.
- Git instalado.
- Visual Studio Code ou outro editor de código (opcional).
- Navegador web atualizado.

Para verificar se o Python e o Git estão instalados, utilize os comandos:

```bash
python --version
pip --version
git --version
```

No Windows, caso o comando `python` não funcione, tente:

```bash
py --version
```

## Como configurar o projeto na sua máquina

### 1. Clone o repositório

```bash
git clone https://github.com/Madu-rsd/Plataforma-de-Gerenciamento-e-Vendas-de-Gas-e-agua.git
cd Plataforma-de-Gerenciamento-e-Vendas-de-Gas-e-agua
```

O comando `git clone` baixa uma cópia completa do projeto para a sua máquina.

### 2. Crie o ambiente virtual

O ambiente virtual isola as dependências do projeto do resto do sistema:

```bash
python -m venv ./venv
```

Ative o ambiente.

No Windows (Prompt de Comando):

```cmd
venv\Scripts\activate
```

No Windows (PowerShell):

```powershell
.\venv\Scripts\Activate.ps1
```

No Linux ou Mac:

```bash
source venv/bin/activate
```

Quando ativar, o terminal passa a mostrar `(venv)` no início da linha.

### 3. Instale as dependências

O arquivo `requirements.txt` lista tudo o que o projeto precisa. Com a venv ativada, execute:

```bash
pip install -r requirements.txt
```

Isso instala o Django e o python-dotenv de uma só vez.

### 4. Crie o arquivo `.env`

Copie o arquivo modelo e renomeie para `.env`:

```bash
cp .env.example .env
```

No Windows, se o comando `cp` não funcionar:

```cmd
copy .env.example .env
```

Abra o `.env`. Ele contém:

```
SECRET_KEY=
DEBUG=True
```

A `SECRET_KEY` está vazia de propósito. Ela precisa ser gerada por cada pessoa, porque nunca é enviada para o GitHub.

### 5. Gere a sua `SECRET_KEY`

Com o ambiente ativado, execute:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

O terminal imprime uma chave aleatória, parecida com esta:

```
django-insecure-9x#k2$m4v@q7w8e9r1t2y3u4i5o6p7a8s9d0f1g2h3j4k5l6
```

### 6. Cole a chave no `.env`

Copie a chave impressa e cole no arquivo, sem aspas e sem espaços:

```
SECRET_KEY=django-insecure-9x#k2$m4v@q7w8e9r1t2y3u4i5o6p7a8s9d0f1g2h3j4k5l6
DEBUG=True
```

Cada pessoa pode usar a sua própria chave. O projeto funciona normalmente com chaves diferentes, pois ela serve apenas para assinar sessões e cookies.

### 7. Crie o banco de dados

O arquivo `db.sqlite3` também não vai para o GitHub. Cada máquina precisa criar o seu banco local:

```bash
python manage.py migrate
```

### 8. Carregue os produtos do catálogo

Como o banco começa vazio, carregue os produtos iniciais:

```bash
python manage.py loaddata produtos_iniciais
```

Use esse comando somente uma vez, em um banco que ainda não tenha produtos.

### 9. Crie o usuário administrador

O primeiro administrador é criado pelo terminal:

```bash
python manage.py createsuperuser
```

Informe nome de usuário, **e-mail** e senha quando o terminal solicitar. O login na plataforma é feito pelo e-mail, por isso ele é obrigatório. Todo superusuário já é administrador da plataforma.

Depois de entrar, o administrador usa a tela **Usuários** para cadastrar os entregadores. Os clientes se cadastram sozinhos pela página de cadastro.

### 10. Rode o projeto

```bash
python manage.py runserver
```

Acesse http://localhost:8000/ no navegador.

Para encerrar o servidor, pressione `CTRL + C` no terminal.

## Como executar os testes

O projeto possui testes automatizados que verificam o cadastro, o login, as permissões de cada perfil, o cadastro de produtos, os pedidos, a atribuição de entregadores e o fluxo completo da entrega:

```bash
python manage.py test
```

Ao final, o terminal deve mostrar `OK`.

## Segurança

- Senhas armazenadas com criptografia (hash).
- Proteção contra ataques CSRF em todos os formulários.
- Validação dos dados no servidor.
- Bloqueio temporário após tentativas excessivas de login.
- Permissões por perfil verificadas no servidor.
- Chave secreta e configurações sensíveis guardadas no arquivo `.env`, que não vai para o GitHub.

## Estrutura do projeto

O projeto utiliza a organização de arquivos do Django, com templates para as páginas HTML e arquivos estáticos para a estilização e o JavaScript.

A estrutura geral inclui:

```text
Plataforma-de-Gerenciamento-e-Vendas-de-Gas-e-agua/
│
├── pedidos/              (pedidos, itens, atribuição e status)
├── produtos/             (catálogo e gerenciamento de produtos)
├── usuarios/             (login, cadastro, perfis e permissões)
│
├── setup/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
│
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── pedidos.js
│
├── Templates/
│
├── .env.example
├── .gitignore
├── manage.py
├── README.md
└── requirements.txt
```

Os arquivos `.env`, `db.sqlite3` e a pasta `venv/` são criados em cada máquina e não são enviados para o GitHub.

## Integrantes

- Maria Clara Pinheiro Alves
- Anny Gabriele Militão de Paulo
- Maria Eduarda Rosendo de Paulo

## Instituição

Instituto Federal de Educação, Ciência e Tecnologia do Rio Grande do Norte (IFRN).

Curso Técnico em Informática.

## Status do projeto

**Versão 1.0.0 — concluído.**

A plataforma conta com cadastro e login, controle de acesso por perfil, gerenciamento de produtos e usuários, realização e acompanhamento de pedidos, atribuição de entregadores e atualização do status das entregas.