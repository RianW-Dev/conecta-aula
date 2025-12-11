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

- Python 3.8+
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

## 🔄 Atualizações Recentes (Dezembro 2024)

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

Desenvolvido com ❤️ usando Flask, SQLite e boas práticas de desenvolvimento web.
