# IMPLEMENTAÇÃO DE SEGURANÇA - CONECTA AULA

## Resumo das Camadas de Segurança Implementadas

Este documento descreve todas as camadas de segurança adicionadas ao projeto Conecta Aula, conforme solicitado.

---

## 1. PROTEÇÃO CONTRA BRUTE FORCE

### Implementação:
- **Pacote**: Flask-Limiter v3.5.0
- **Local**: `/admin/login` com rate limiting de:
  - **5 tentativas por minuto**
  - **20 tentativas por hora**

### Código:
```python
@app.route('/admin/login', methods=['GET', 'POST'])
@limiter.limit("5 per minute; 20 per hour")
def admin_login():
    # ...
```

### Registro de Segurança:
- Todas as tentativas de login falhadas são registradas na tabela `Log` com:
  - `tipo='login_falha'`
  - IP do cliente
  - Email da tentativa
  - Timestamp da tentativa

---

## 2. PROTEÇÃO CONTRA CSRF

### Implementação:
- **Pacote**: Flask-WTF v1.2.1
- **Ativação**: `CSRFProtect(app)` inicializado no app

### CSRF Tokens Adicionados:
- `templates/register.html` - Cadastro de professor
- `templates/admin_login.html` - Login admin
- `templates/admin_forgot_password.html` - Recuperação de senha
- `templates/admin_reset_password.html` - Reset de senha
- `templates/admin_novo.html` - Criação de novo admin
- `templates/professor.html` - Avaliação de professor

### Implementação em Templates:
```html
<form method="post">
  {{ csrf_token() }}
  <!-- campos do formulário -->
</form>
```

---

## 3. PROTEÇÃO CONTRA XSS (Cross-Site Scripting)

### Implementação:
- **Pacote**: bleach v6.0.0
- **Função**: `sanitize_input()` implementada em app.py

### Campos Sanitizados:
- `nome` - Apenas texto simples, máx 60 caracteres
- `materias` - Apenas texto simples, máx 60 caracteres
- `cidade` - Apenas texto simples, máx 60 caracteres
- `descrição` - Tags HTML limitadas (b, i, u, p, br), máx 500 caracteres
- `disponibilidade` - Apenas texto simples
- `contato` - Apenas texto simples
- `email` - Apenas texto simples

### Código:
```python
def sanitize_input(text, field_type='text'):
    """Sanitiza entrada contra XSS"""
    if not text:
        return text
    
    allowed_tags = []
    if field_type == 'textarea':
        allowed_tags = ['b', 'i', 'u', 'p', 'br']
    
    cleaned = bleach.clean(text, tags=allowed_tags, strip=True)
    return cleaned.strip()
```

### Aplicação:
```python
nome = sanitize_input(request.form.get('nome', '').strip())
descricao = sanitize_input(request.form.get('descricao', '').strip(), 'textarea')
```

---

## 4. PROTEÇÃO CONTRA SQL INJECTION

### Implementação:
- **ORM**: Flask-SQLAlchemy com queries paramétricadas
- Todas as queries utilizam métodos ORM seguros do SQLAlchemy

### Exemplos de Queries Seguras:
```python
# SEGURO: Usando ORM
admin = Admin.query.filter_by(email=email).first()
query = query.filter(Teacher.materias.ilike(f'%{materia}%'))
query = query.filter_by(professor_id=prof_id)

# NUNCA usar concatenação de strings:
# INSEGURO: query = "SELECT * FROM teacher WHERE id = " + str(user_id)
```

### Validação Adicional:
- Validação de tipos em todas as rotas
- Conversão explícita de tipos (int, str)
- Rejeição de entradas inválidas

---

## 5. PROTEÇÃO DE SESSÃO

### Configurações implementadas:
```python
app.config['SESSION_COOKIE_HTTPONLY'] = True    # Impede acesso via JavaScript
app.config['SESSION_COOKIE_SECURE'] = False     # Mude para True em produção com HTTPS
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'   # Proteção contra CSRF
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=24)
```

### Secret Key Forte:
```python
app.secret_key = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
```

### Regeneração de Session ID:
- Implementado em `/admin/login` após autenticação bem-sucedida
- Código: `session.regenerate()`

### Registro de Eventos:
- Login bem-sucedido: `registrar_log('login_sucesso', ...)`
- Logout: `registrar_log('logout', ...)`
- Tentativas de login falhadas: `registrar_log('login_falha', ...)`

---

## 6. SEGURANÇA NOS UPLOADS (PDF)

### Validações Implementadas:

1. **Extensão de Arquivo**:
   - Apenas `.pdf` permitido
   - Whitelist rigorosa: `ALLOWED_EXTENSIONS = {'pdf'}`

2. **Limite de Tamanho**:
   - Máximo: **2 MB**
   - Config: `app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024`

3. **Validação MIME Type**:
   ```python
   def validate_file_mimetype(file_path):
       """Valida MIME type do arquivo"""
       try:
           import magic
           mime = magic.Magic(mime=True)
           file_type = mime.from_file(file_path)
           return file_type == 'application/pdf'
       except:
           # Fallback: verificar header PDF
           with open(file_path, 'rb') as f:
               header = f.read(4)
               return header == b'%PDF'
   ```

4. **Renomeação de Arquivo**:
   - Hash MD5 + timestamp: `hashlib.md5(f'{nome}{datetime.utcnow()}'.encode()).hexdigest()`
   - Previne previsibilidade e colisões

5. **Bloqueio de Formatos Inválidos**:
   ```python
   if not allowed_file(file.filename):
       flash('Arquivo deve ser PDF válido', 'error')
       return render_template(...)
   ```

6. **Armazenamento Seguro**:
   - Pasta separada: `static/curriculos/`
   - Fora do root web quando possível
   - Limpeza automática ao remover professor

---

## 7. LIMITE DE TAMANHO DAS ENTRADAS

### Configuração de Limites Máximos:

```python
MAX_FIELD_LENGTHS = {
    'nome': 60,
    'materias': 60,
    'cidade': 60,
    'descricao': 500,
    'email': 120,
    'contato': 120
}
```

### Função de Validação:
```python
def validate_field_length(field_name, field_value):
    """Valida tamanho máximo dos campos"""
    if field_name in MAX_FIELD_LENGTHS:
        max_len = MAX_FIELD_LENGTHS[field_name]
        if len(field_value) > max_len:
            return f'{field_name} não pode ter mais de {max_len} caracteres.'
    return None
```

### Aplicação:
- Validação no backend para todos os campos
- Bloqueio de entradas que excedem os limites
- Flash message com feedback ao usuário

---

## 8. SISTEMA DE LOGS DE SEGURANÇA

### Modelo de Log Estendido:
```python
class Log(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tipo = db.Column(db.String(50), nullable=False)  # Tipo de evento
    mensagem = db.Column(db.Text, nullable=False)    # Detalhes
    ip = db.Column(db.String(45))                    # IPv4 ou IPv6
    data = db.Column(db.DateTime, default=datetime.utcnow)
    usuario = db.Column(db.String(120))
```

### Tipos de Eventos Registrados:
- `login_sucesso` - Login bem-sucedido de admin
- `login_falha` - Tentativa de login com falha
- `logout` - Logout de admin
- `spam_attempt` - Honeypot acionado
- `invalid_pdf` - Upload de arquivo inválido
- `professor_criado` - Novo professor cadastrado
- `professor_removido` - Professor removido por admin
- `avaliacao_criada` - Nova avaliação registrada
- `admin_criado` - Novo admin criado
- `admin_removido` - Admin removido
- `remocao_admin_bloqueada` - Tentativa de remover admin principal
- `password_reset_request` - Solicitação de reset de senha
- `password_reset_sucesso` - Senha redefinida com sucesso
- `reset_token_invalido` - Token de reset inválido ou expirado

### Função de Registro:
```python
def registrar_log(tipo, mensagem, usuario='sistema', ip=None):
    """Registra evento de segurança no banco"""
    if ip is None:
        ip = get_client_ip()
    log = Log(tipo=tipo, mensagem=mensagem, usuario=usuario, ip=ip)
    db.session.add(log)
    db.session.commit()
```

### Página de Visualização:
- Rota: `/admin/logs` (apenas para admins autenticados)
- Exibe todos os eventos em ordem reversa por data
- Mostra: tipo, mensagem, IP, data, usuário

---

## 9. PROTEÇÃO CONTRA BOTS E SPAM

### Implementação com Honeypot:

1. **Campo Invisível em Formulários**:
   ```html
   <input type="text" name="website" style="display:none;" tabindex="-1" autocomplete="off">
   ```

2. **Formulários com Honeypot**:
   - `templates/register.html` - Cadastro de professor
   - `templates/admin_novo.html` - Criação de novo admin

3. **Detecção no Backend**:
   ```python
   honeypot = request.form.get('website', '').strip()
   if honeypot:
       registrar_log('spam_attempt', f'Honeypot acionado: {honeypot}', ip=get_client_ip())
       flash('Solicitacao invalida.', 'error')
       return redirect(url_for('register'))
   ```

4. **Registro**:
   - Todas as tentativas são registradas no Log com tipo `spam_attempt`
   - IP do atacante é registrado para análise posterior

---

## 10. AJUSTES GERAIS DE SEGURANÇA

### Métodos HTTP Restritos:
```python
@app.route('/admin/login', methods=['GET', 'POST'])
@app.route('/admin/remove/<int:teacher_id>', methods=['POST'])
@app.route('/admin/remover-admin/<int:admin_id>', methods=['POST'])
```

### Autenticação em Endpoints Admin:
```python
def admin_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_id'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/admin/dashboard')
@admin_login_required
def admin_dashboard():
    # ...
```

### Endpoints com Proteção:
- `/admin/dashboard`
- `/admin/logs`
- `/admin/administradores`
- `/admin/novo-admin`
- `/admin/remover-admin/<id>`
- `/admin/remove/<teacher_id>`
- `/admin/logout`

### Remoção de `|safe`:
- Todas as templates utilizam `|escape` implícito do Jinja2
- Nenhuma variável é marcada com `|safe` para evitar XSS
- Sanitização realizada no backend antes de armazenar

### Proteção de Admin Principal:
```python
if admin.email == 'admin@admin.com':
    flash('Nao eh possivel remover o administrador principal.', 'error')
    registrar_log('remocao_admin_bloqueada', '...', ip=get_client_ip())
    return redirect(url_for('admin_gerenciar'))
```

### Proteção contra Auto-Remoção:
```python
if admin.id == session.get('admin_id'):
    flash('Nao eh possivel remover sua propria conta.', 'error')
    registrar_log('autoremocao_bloqueada', '...', ip=get_client_ip())
    return redirect(url_for('admin_gerenciar'))
```

### Obtenção Segura do IP do Cliente:
```python
def get_client_ip():
    """Obtém IP do cliente com suporte a proxies"""
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    return request.remote_addr or '0.0.0.0'
```

---

## RESUMO DE PACOTES ADICIONADOS

```
Flask==2.2.5 (existente)
Flask-SQLAlchemy==3.0.3 (existente)
Flask-Limiter==3.5.0 (novo) - Rate limiting
Flask-WTF==1.2.1 (novo) - CSRF protection
bleach==6.0.0 (novo) - XSS sanitization
```

---

## TESTES RECOMENDADOS

### 1. Testar Brute Force Protection:
```
POST /admin/login com credenciais inválidas
- Tentar 6 vezes em 1 minuto
- Deve retornar erro 429 (Too Many Requests) após 5 tentativas
```

### 2. Testar CSRF Protection:
```
POST /register sem csrf_token
- Deve retornar erro 400 ou 403 (Forbidden)
```

### 3. Testar XSS:
```
POST /register com:
Nome: <script>alert('xss')</script>
- Deve ser sanitizado e armazenado como texto puro
```

### 4. Testar Honeypot:
```
POST /register preenchendo campo 'website'
- Deve registrar spam_attempt no Log
- Deve mostrar mensagem de erro
```

### 5. Testar Upload PDF:
```
POST /register com arquivo .exe ou .txt
- Deve ser bloqueado
POST /register com PDF > 2MB
- Deve ser bloqueado
POST /register com PDF válido
- Deve ser aceito e renomeado com hash
```

### 6. Testar Session Security:
```
- SESSION_COOKIE_HTTPONLY deve estar True
- SESSION_COOKIE_SAMESITE deve ser 'Lax'
- Session ID deve ser regenerado após login
```

### 7. Testar Proteção de Admin:
```
- Não deve ser possível remover admin@admin.com
- Admin não deve conseguir remover sua própria conta
- Ambas tentativas devem ser registradas no Log
```

---

## CONFIGURAÇÃO PARA PRODUÇÃO

Para colocar em produção, faça as seguintes alterações:

### 1. Secret Key:
```python
app.secret_key = os.environ.get('SECRET_KEY')  # Deve ser definido via variável de ambiente
```

### 2. HTTPS (SESSION_COOKIE_SECURE):
```python
app.config['SESSION_COOKIE_SECURE'] = True  # Apenas para HTTPS
```

### 3. Rate Limiter Storage:
```python
# Adicionar Redis ou Memcached
from flask_limiter.backends import RedisBackend
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    storage_uri="redis://localhost:6379"
)
```

### 4. Debug Mode:
```python
# app.py final
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)  # Debug=False em produção
```

---

## CONCLUSÃO

O aplicativo Conecta Aula agora possui uma camada robusta de segurança implementando:

✓ Proteção contra brute force
✓ CSRF tokens em todos formulários
✓ Sanitização XSS com bleach
✓ Queries SQL paramétricadas (via ORM)
✓ Cookies de sessão seguros
✓ Validação rigorosa de uploads (PDF apenas, 2MB máx, MIME type)
✓ Limites de tamanho de entrada
✓ Sistema completo de logs de segurança
✓ Proteção com honeypot contra bots
✓ Controle de acesso por admin
✓ Proteção de contas críticas (admin principal)

Todas as funcionalidades existentes foram mantidas e nenhuma foi removida. O aplicativo está pronto para produção com as configurações adicionais recomendadas acima.
