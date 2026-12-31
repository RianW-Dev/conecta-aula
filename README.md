# Conecta Aula

O Conecta Aula é uma plataforma em desenvolvimento para aproximar alunos, professores e instituições de ensino. O projeto reúne busca de profissionais, perfis de professores e oportunidades publicadas por escolas.

## O que existe no MVP

### Para alunos e pessoas que procuram aulas
- Criar uma conta e procurar professores por disciplina, cidade, modalidade e disponibilidade.
- Consultar perfis de professores aprovados.
- Entrar em contato diretamente com o profissional para combinar aulas, horários e valores.

### Para professores
- Criar uma conta e um perfil profissional.
- Informar disciplinas, formação, experiência, modalidade, disponibilidade e contato.
- Anexar currículo em PDF.
- Após aprovação do perfil, consultar oportunidades de instituições verificadas.
- Enviar candidaturas e acompanhar o status em **Minhas candidaturas**.

### Para escolas e instituições
- Criar uma conta institucional e acessar um painel separado.
- Cadastrar oportunidades e acompanhar as candidaturas recebidas.
- Selecionar ou recusar candidatos.
- A publicação no mural público depende da verificação administrativa e de a instituição estar ativa.

### Administração
- Aprovar perfis de professores.
- Verificar, desativar e reativar instituições.
- Acompanhar oportunidades, candidaturas, mensagens e indicadores do sistema.

## Limites atuais do MVP

- A recuperação automática de senha por e-mail ainda não está disponível.
- Não existe checkout, cobrança ou assinatura automática.
- Planos institucionais estão em validação.
- Pagamentos e detalhes das aulas são combinados diretamente entre as partes.
- O Conecta Aula não garante contratação, aulas ou resultado pedagógico.
- O armazenamento privado de currículos precisa estar configurado em disco persistente antes de receber documentos reais em produção.

## Tecnologias

- Python e Flask
- Flask-Login, Flask-WTF e Flask-Limiter
- SQLAlchemy
- SQLite para desenvolvimento/prévia e PostgreSQL recomendado para produção
- Gunicorn para servir a aplicação

A versão de execução configurada para o Render está em `runtime.txt`. A suíte automatizada é executada no Python 3.11 e 3.14.

## Rodar uma prévia no Windows

A forma mais simples é baixar a branch de desenvolvimento, extrair o ZIP e executar `preview.bat`.

O script:
1. cria o ambiente virtual `.venv`;
2. instala as dependências;
3. prepara um banco de demonstração isolado;
4. cria dados fictícios para os perfis de administração, escola e professor;
5. inicia o servidor apenas em `127.0.0.1` e abre o navegador.

As contas impressas pelo script de prévia são exclusivas dessa instalação local. Não reutilize essas credenciais em produção.

## Rodar manualmente

Requer Python 3.11 ou superior.

```bash
python -m venv .venv
```

Linux/macOS:

```bash
source .venv/bin/activate
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Instale as dependências:

```bash
python -m pip install -r requirements.txt
```

Configure pelo menos uma chave de sessão local e as credenciais iniciais do administrador:

Linux/macOS:

```bash
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export INITIAL_ADMIN_EMAIL="admin@exemplo.com"
export INITIAL_ADMIN_PASSWORD="use-uma-senha-com-pelo-menos-12-caracteres"
```

PowerShell:

```powershell
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
$env:INITIAL_ADMIN_EMAIL = "admin@exemplo.com"
$env:INITIAL_ADMIN_PASSWORD = "use-uma-senha-com-pelo-menos-12-caracteres"
```

Depois:

```bash
python app.py
```

Abra `http://127.0.0.1:5000`.

Sem `DATABASE_URL`, a aplicação utiliza um banco SQLite local chamado `teachers.db`. Esse arquivo é ignorado pelo Git e não deve ser enviado ao repositório.

## Testes e auditoria de dependências

```bash
pytest -q
pip-audit -r requirements.txt
```

O GitHub Actions executa os testes e a auditoria de dependências nas versões de Python 3.11 e 3.14.

## Configuração para produção

Antes de uma operação pública, consulte [DEPLOY.md](DEPLOY.md). Em especial, configure:

- `SECRET_KEY` forte, fixa e armazenada como segredo.
- PostgreSQL persistente em `DATABASE_URL`.
- Redis em `RATELIMIT_STORAGE_URL` para rate limiting compartilhado.
- `INITIAL_ADMIN_EMAIL` e `INITIAL_ADMIN_PASSWORD`.
- Um caminho persistente e privado em `CONECTA_PRIVATE_UPLOAD_PATH` para os currículos.
- Backups, monitoramento e procedimento de resposta a incidentes.

O serviço Render de prévia não equivale a uma implantação de produção. O filesystem do serviço é efêmero e não deve ser usado como armazenamento definitivo de currículos ou banco de dados.

## Documentação

- [Guia de implantação](DEPLOY.md)
- [Registro de alterações](CHANGELOG.md)
- [Índice da documentação](DOCUMENTATION_INDEX.md)

Os documentos de Termos e Privacidade descrevem o comportamento atual do MVP e ainda precisam de revisão jurídica e de preenchimento dos dados do responsável antes da abertura pública.
