# Conecta Aula

**Plataforma que conecta educadores qualificados com quem precisa de ensino de qualidade**

Sistema web desenvolvido com Python + Flask para conectar professores com alunos, permitindo cadastro, busca, avaliações e gestão de perfis.

---

## 🚀 Funcionalidades

### Para Usuários (Quem Procura Professor)
- ✅ Cadastro rápido com email e senha
- ✅ Busca de professores com filtros (matéria, cidade, modalidade, horário)
- ✅ Visualização de perfis públicos de professores
- ✅ Sistema de avaliações (notas e comentários)
- ✅ Contato direto via WhatsApp/Telegram
- ✅ Gerenciamento de perfil pessoal

### Para Professores
- ✅ Cadastro completo com criação automática de conta
- ✅ **Perfil unificado** - edição de dados pessoais e profissionais em uma única página
- ✅ Upload de currículo (PDF)
- ✅ Informações de formação acadêmica
- ✅ Definição de preço, disponibilidade e modalidade
- ✅ Visualização do perfil público (como aparece para alunos)
- ✅ Aguarda aprovação do administrador antes de aparecer nas buscas

### Para Administradores
- ✅ Painel administrativo completo
- ✅ Aprovação/rejeição de cadastros de professores
- ✅ Gerenciamento de mensagens de contato
- ✅ **Criação de contas para professores existentes** (professores cadastrados antes do sistema de login)
- ✅ Sistema de logs de auditoria
- ✅ Recuperação de senha via email

---

## 🎨 Melhorias Recentes

### Interface Moderna
- ✅ **Nova página inicial** com Hero Section, cards de acesso rápido e seção de benefícios
- ✅ **Login com cards interativos** (Professor / Procuro Professor)
- ✅ **Cadastro redesenhado** com seções organizadas e validações client-side
- ✅ **Busca de professores** só mostra resultados após aplicar filtros
- ✅ Design responsivo e animações sutis

### Experiência do Usuário
- ✅ Linguagem mais inclusiva ("Procuro Professor" ao invés de "Aluno")
- ✅ Menu de navegação inteligente (esconde "Encontrar professores" para quem já é professor)
- ✅ Perfil unificado para professores (dados pessoais + profissionais em uma página)
- ✅ Botão "Ver Meu Perfil Público" para professores

### Segurança
- ✅ Sistema de autenticação unificado (email + senha)
- ✅ Hash de senhas com pbkdf2:sha256
- ✅ Proteção CSRF em todos os formulários
- ✅ Sanitização de inputs
- ✅ Validação de arquivos (PDF para currículo, imagens para perfil)
- ✅ Rate limiting para prevenir abuso

---

## 📋 Requisitos

- Python 3.9+
- SQLite (incluído no Python)
- Navegador moderno

---

## 🛠️ Instalação e Execução

### No Linux/macOS
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

### No Windows (PowerShell)
```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Depois de iniciar, abra `http://127.0.0.1:5000/` no navegador.

---

## 📁 Estrutura do Projeto

```
conecta-aula/
├── app.py                      # Servidor Flask e rotas
├── teachers.db                 # Banco SQLite (criado automaticamente)
├── requirements.txt            # Dependências Python
├── templates/                  # Templates HTML (Jinja2)
│   ├── index.html             # Página inicial
│   ├── login.html             # Login com cards
│   ├── register.html          # Cadastro de professor
│   ├── signup.html            # Cadastro de usuário
│   ├── profile.html           # Perfil unificado (professor)
│   ├── profile_user.html      # Perfil de usuário comum
│   ├── teachers.html          # Busca de professores
│   ├── professor_profile.html # Perfil público do professor
│   └── admin/                 # Templates administrativos
└── static/                     # Arquivos estáticos
    ├── css/
    ├── js/
    ├── curriculos/            # Currículos em PDF
    └── profile_pics/          # Fotos de perfil
```

---

## 🔐 Acesso Administrativo

Para criar um administrador, use o console Python:

```python
from app import app, db, Admin
from werkzeug.security import generate_password_hash

with app.app_context():
    admin = Admin(
        nome="Seu Nome",
        email="admin@example.com",
        password_hash=generate_password_hash("sua_senha", method="pbkdf2:sha256")
    )
    db.session.add(admin)
    db.session.commit()
```

Acesse o painel em: `http://127.0.0.1:5000/admin/login`

---

## 🗄️ Modelos de Dados

### User
- Informações pessoais (nome, email, bio, cidade, foto)
- Autenticação (password_hash)

### Teacher
- Dados profissionais (matérias, modalidade, preço, disponibilidade)
- Formação acadêmica (status, detalhes, currículo)
- Status de aprovação

### Avaliacao
- Nota (1-5 estrelas)
- Comentário
- Vinculada ao professor

### Admin
- Gerenciamento da plataforma
- Sistema de recuperação de senha

### Mensagem
- Contatos via formulário
- Status (lida/não lida, respondida)

### Log
- Auditoria de ações
- IP e timestamp

---

## 🎯 Fluxo de Uso

### Para Professores
1. Acessa `/register` e preenche dados pessoais + profissionais
2. Conta User é criada automaticamente
3. Login automático após cadastro
4. Aguarda aprovação do admin
5. Após aprovação, perfil aparece nas buscas
6. Pode editar tudo em `/profile` (perfil unificado)

### Para Usuários
1. Acessa `/signup` e cria conta
2. Faz login em `/login`
3. Busca professores em `/teachers` com filtros
4. Visualiza perfis e avalia professores
5. Contata via WhatsApp/Telegram

### Para Administradores
1. Login em `/admin/login`
2. Aprova/rejeita professores
3. Gerencia mensagens
4. Cria contas para professores antigos (se necessário)

---

## 🔄 Atualizações Recentes (Dezembro 2025)

- ✅ Sistema de login unificado com email/senha
- ✅ Cadastro de professor com criação automática de conta User
- ✅ Nova página inicial moderna e responsiva
- ✅ Perfil unificado para professores (dados pessoais + profissionais)
- ✅ Menu de navegação inteligente (esconde opções irrelevantes)
- ✅ Busca de professores com filtros obrigatórios
- ✅ Linguagem mais inclusiva
- ✅ Funcionalidade admin para criar contas de professores existentes
- ✅ Botão "Ver Meu Perfil Público" para professores

---

## 📝 Licença

Este projeto é um MVP educacional.

---

## 👨‍💻 Desenvolvedor

Desenvolvido usando Flask, SQLite e boas práticas de desenvolvimento web.


---

## Conecta Gestão — MVP institucional

A evolução institucional está sendo desenvolvida na branch `feat/conecta-gestao-mvp`. O módulo permite que escolas criem uma conta institucional separada, publiquem oportunidades de substituição e acompanhem candidaturas de professores.

### Fluxo atual

1. A instituição cria sua conta em `/instituicoes/cadastro`.
2. A instituição acessa `/instituicoes/login` e gerencia suas oportunidades em `/instituicoes/painel`.
3. O administrador geral verifica a instituição em `/admin/instituicoes`.
4. Oportunidades de instituições ativas e verificadas aparecem em `/oportunidades`.
5. Professores com perfil aprovado podem demonstrar interesse.
6. O professor acompanha o histórico e o status em `/minhas-candidaturas`.
7. A instituição analisa as candidaturas e seleciona um profissional.

### Inicialização do administrador

Em instalações novas, configure `INITIAL_ADMIN_EMAIL`, `INITIAL_ADMIN_PASSWORD` (mínimo de 12 caracteres) e, opcionalmente, `INITIAL_ADMIN_NAME`. O administrador não é recriado a cada inicialização. Consulte `DEPLOY.md` para o procedimento de atualização da conta legada.

### Observações do MVP

- O módulo institucional utiliza tabelas próprias e mantém os modelos legados de alunos e professores.
- A publicação pública depende da verificação administrativa da instituição.
- A candidatura exige um perfil de professor aprovado.
- Pagamentos, planos comerciais, notificações por email, múltiplas unidades escolares e recuperação de senha institucional ainda não fazem parte deste MVP.
- Antes do uso em produção, configure segredos, PostgreSQL e armazenamento privado para currículos/documentos; revise também o arquivo de banco SQLite atualmente versionado no repositório.

## Prévia local no Windows

Para abrir uma versão demonstrativa no seu navegador, [baixe o ZIP da branch de prévia](https://github.com/RianW-Dev/conecta-aula/archive/refs/heads/feat/conecta-gestao-mvp.zip), extraia o projeto e dê dois cliques em `preview.bat`.

O iniciador:
- cria um ambiente Python isolado em `.venv`;
- instala as dependências;
- cria um banco local exclusivo chamado `preview_conecta.db`, sem reutilizar `teachers.db`;
- adiciona dados fictícios para testar os fluxos de administrador, instituição e professor;
- abre automaticamente `http://127.0.0.1:5000`.

### Contas demonstrativas locais

| Perfil | Email | Senha |
|---|---|---|
| Administrador | `admin@conectaaula.local` | `Conecta-Preview-2026!` |
| Escola | `escola@demo.conectaaula.local` | `Escola-Demo-2026!` |
| Professora | `professor@demo.conectaaula.local` | `Professor-Demo-2026!` |

Essas contas e senhas são exclusivas da prévia local. Não publique esse banco nem use essas credenciais em produção. Para encerrar o servidor, volte à janela do terminal e pressione `Ctrl+C`.

## Conecta Gestão — planos

A página `/para-instituicoes` apresenta o piloto gratuito e os planos pagos em validação. Ainda não há checkout, cobrança ou assinatura automática; a página permite que escolas manifestem interesse enquanto o modelo comercial é validado.
