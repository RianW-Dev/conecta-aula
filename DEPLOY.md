 DEPLOY.md

Notas de deployment do conecta-aula

Este arquivo documenta as variáveis de ambiente recomendadas e os comandos necessários para rodar o app em ambientes semelhantes à produção.



Variáveis de ambiente obrigatórias

* **`SECRET_KEY`** — Uma chave secreta forte e aleatória usada pelo Flask. Exemplo:
  `$(python -c "import secrets; print(secrets.token_hex(32))")`
* **`RATELIMIT_STORAGE_URL`** — Backend de armazenamento para o Flask-Limiter. Em produção deve-se usar Redis. Exemplo:
  `redis://:password@redis-host:6379/0`
* **`FLASK_ENV`** — Use `production` em produção. Para testes locais, pode usar `development`.
* **`SESSION_COOKIE_SECURE`** — Deve ser `True` em produção (requer HTTPS). No código isso aparece como:
  `app.config['SESSION_COOKIE_SECURE'] = True` quando `FLASK_ENV=production`.

Opcionais / recomendadas

* `EMAIL_HOST` / `EMAIL_PORT` / `EMAIL_USERNAME` / `EMAIL_PASSWORD` — Configurações SMTP usadas para e-mails de recuperação de senha ou notificações.

---

Rodando Redis (local / testes)

Se quiser testar o rate-limiter usando Redis localmente, a forma mais simples é rodar Redis via Docker:

```powershell
# Executa um container Redis (sem senha, apenas para testes locais)
docker run -d --name redis-local -p 6379:6379 redis:7

# Exemplo de valor para RATELIMIT_STORAGE_URL (PowerShell)
$env:RATELIMIT_STORAGE_URL = 'redis://localhost:6379/0'
```

Se estiver usando um Redis gerenciado, defina `RATELIMIT_STORAGE_URL` com a URL fornecida (incluindo senha, caso necessário):

```
redis://:mypassword@redis.example.com:6379/0
```

---

Exemplo: definir variáveis e rodar o app (PowerShell)

```powershell
# Ativar o virtualenv
.\venv\Scripts\Activate

# Instalar dependências
python -m pip install -r requirements.txt

# Definir variáveis obrigatórias (exemplos)
$env:SECRET_KEY = 'replace-with-strong-secret'
$env:RATELIMIT_STORAGE_URL = 'redis://localhost:6379/0'
$env:FLASK_ENV = 'development' # ou 'production'

# Rodar o app
python -m flask run
# ou diretamente (o app.py do repositório suporta python app.py)
python app.py
```

Notas:

* Quando `RATELIMIT_STORAGE_URL` não é definida, o app usa um rate-limiter em memória (não adequado para produção).
* Sempre configure `SESSION_COOKIE_SECURE = True` em produção e sirva o app via HTTPS.



Recomendações para produção

* Use um gerenciador de segredos adequado para armazenar `SECRET_KEY` e credenciais SMTP/Redis.
* Use Redis ou outro backend compartilhado para o Flask-Limiter, garantindo limites consistentes entre instâncias.
* Deixe o app atrás de um proxy reverso (nginx, load balancer ou TLS da própria plataforma) para lidar com HTTPS.
* Use gerenciadores de processos (systemd, gunicorn ou serviço da plataforma) para rodar a aplicação — **não** use o servidor de desenvolvimento do Flask em produção.
* Para envio de e-mails, utilize provedores transacionais (SendGrid, Mailgun, Amazon SES) e armazene credenciais como variáveis de ambiente.

---

Banco de dados

* O app usa SQLite por padrão (`teachers.db`). Para produção, considere um banco gerenciado (Postgres/MySQL) e ajuste `SQLALCHEMY_DATABASE_URI` conforme necessário.
* Se trocar de banco, faça a migração do schema usando uma ferramenta apropriada (Alembic / Flask-Migrate).

---

Checklist de segurança

* Ative `SESSION_COOKIE_SECURE = True` e garanta HTTPS.
* Garanta que o `SECRET_KEY` seja estático (não regenerado a cada execução) e mantido em segredo.
* Configure `RATELIMIT_STORAGE_URL` apontando para um Redis em produção.
* Remova ou restrinja informações públicas que possam ajudar atacantes (como fizemos ao remover dicas sobre o painel admin da página pública `como_funciona`).
* Valide e faça scan de arquivos enviados; o app já verifica header de PDF e tamanho, mas considere antivírus adicional em produção.




Inicialização do administrador

Em uma instalação nova, configure antes do primeiro deploy:
* `INITIAL_ADMIN_EMAIL` — email do administrador inicial.
* `INITIAL_ADMIN_PASSWORD` — senha forte com pelo menos 12 caracteres.
* `INITIAL_ADMIN_NAME` — nome exibido no painel (opcional).

O sistema não recria nem redefine a conta administrativa a cada inicialização. Em instalações antigas, se ainda existir a conta legada `admin@admin.com` com a senha padrão conhecida, configure as duas primeiras variáveis para atualizá-la durante a inicialização. Remova/roteie qualquer credencial padrão antes de expor o painel à internet.


Armazenamento privado de currículos

Os currículos enviados são gravados fora de `static`, em `private_uploads/curriculos` por padrão. Configure `CONECTA_PRIVATE_UPLOAD_PATH` para apontar para um disco persistente privado ou armazenamento montado quando o serviço for usado em produção. O diretório não deve ser exposto pelo servidor web. O filesystem efêmero do Render não é adequado para guardar currículos de forma durável.
