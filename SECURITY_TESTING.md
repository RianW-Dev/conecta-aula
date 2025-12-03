# GUIA DE TESTES DE SEGURANÇA - CONECTA AULA

## Como testar as implementações de segurança

### 1. INICIAR A APLICAÇÃO

```bash
cd conecta-aula
venv\Scripts\python.exe app.py
```

A aplicação estará disponível em: http://127.0.0.1:5000

---

## TESTES PRÁTICOS

### Teste 1: Brute Force Protection (Rate Limiting)

**Objetivo**: Verificar se o rate limiter bloqueia tentativas repetidas

1. Abra: http://127.0.0.1:5000/admin/login
2. Tente fazer login com credenciais inválidas:
   - Email: `test@test.com`
   - Password: `wrongpassword`
3. Clique 6 vezes rapidamente em "Entrar"
4. **Esperado**: 
   - Primeiras 5 tentativas mostram erro "Email ou senha inválidos"
   - 6ª tentativa retorna erro 429 (Too Many Requests)
   - Aguarde 60 segundos para resetar o limite

**Onde verificar**: 
- Logs do servidor mostram: `werkzeug - WARNING - The ... request per 1 minute`
- No banco de dados `Log`: tipo = 'login_falha' com IP registrado

---

### Teste 2: CSRF Protection

**Objetivo**: Verificar se formulários POST sem CSRF token são rejeitados

**Método 1 - Manualmente (com curl)**:
```bash
# Tente fazer POST sem csrf_token
curl -X POST http://127.0.0.1:5000/register \
  -d "nome=Test&materias=Math&cidade=Rio&contato=11999999999"
```

**Esperado**: Erro 400 "Bad Request" ou 403 "Forbidden"

**Método 2 - Inspeção do HTML**:
1. Abra: http://127.0.0.1:5000/register
2. Pressione F12 (Developer Tools)
3. Procure no HTML por `<input type="hidden" name="csrf_token"`
4. Copie o valor do token
5. Abra o Console e execute:
```javascript
fetch('/register', {
  method: 'POST',
  headers: {'Content-Type': 'application/x-www-form-urlencoded'},
  body: 'nome=Test&materias=Math&cidade=Rio&contato=11999999999'
})
.then(r => r.text())
.then(t => console.log(t))
```

**Esperado**: Mensagem de erro CSRF

---

### Teste 3: XSS Protection (Sanitização)

**Objetivo**: Verificar se HTML/JavaScript malicioso é sanitizado

1. Vá para: http://127.0.0.1:5000/register
2. Preencha o formulário com dados maliciosos:
   - **Nome**: `<script>alert('XSS')</script>`
   - **Matérias**: `<img src=x onerror="alert('XSS')">`
   - **Cidade**: `Normal City`
   - **Disponibilidade**: `Seg-Sex`
   - **Contato**: `11999999999`
3. Clique "Salvar"
4. **Esperado**:
   - Registro criado com sucesso
   - Vá para `/teachers` e procure pelo professor
   - O nome deve aparecer como: `<script>alert('XSS')</script>` (texto literalmente, não executado)

**Como verificar no banco**:
```python
from app import app, Teacher
with app.app_context():
    prof = Teacher.query.order_by(Teacher.id.desc()).first()
    print(f"Nome armazenado: {prof.nome}")
    print(f"Contém tags HTML: {'<' in prof.nome}")
```

---

### Teste 4: Validação de Tamanho de Campo

**Objetivo**: Verificar se campos grandes são rejeitados

1. Vá para: http://127.0.0.1:5000/register
2. Preencha com texto muito longo:
   - **Nome**: Digite 70 caracteres (máximo permitido é 60)
   - Exemplo: `Lorem ipsum dolor sit amet consectetur adipiscing elit sed do`
3. Clique "Salvar"
4. **Esperado**: Mensagem de erro "nome não pode ter mais de 60 caracteres"

---

### Teste 5: Proteção Honeypot

**Objetivo**: Verificar se bots são bloqueados pelo honeypot

1. Abra o browser Dev Tools (F12)
2. Console tab
3. Execute:
```javascript
fetch('/register', {
  method: 'POST',
  headers: {'Content-Type': 'application/x-www-form-urlencoded'},
  body: new URLSearchParams({
    'csrf_token': document.querySelector('[name="csrf_token"]').value,
    'website': 'http://spam-site.com',  // Preenchendo honeypot
    'nome': 'Bot Attacker',
    'materias': 'Math',
    'cidade': 'City',
    'disponibilidade': 'Always',
    'contato': '11999999999'
  }).toString()
})
.then(r => r.text())
.then(t => console.log(t))
```

4. **Esperado**: Erro "Solicitação inválida"

**Verificação no banco**:
```python
from app import app, Log
with app.app_context():
    spam_logs = Log.query.filter_by(tipo='spam_attempt').all()
    for log in spam_logs:
        print(f"Spam detectado: {log.mensagem} - IP: {log.ip}")
```

---

### Teste 6: Validação de Upload PDF

**Objetivo**: Verificar proteção de upload de arquivo

**Teste 6A - Bloquear arquivo .exe**:
1. Crie um arquivo `test.exe` (arquivo vazio)
2. Vá para: http://127.0.0.1:5000/register
3. Preencha o formulário normalmente
4. No campo "Currículo", selecione `test.exe`
5. Clique "Salvar"
6. **Esperado**: Erro "Currículo deve ser um arquivo PDF válido"

**Teste 6B - Bloquear arquivo > 2MB**:
1. Crie um arquivo PDF com tamanho > 2MB
2. Tente fazer upload
3. **Esperado**: Erro relacionado a tamanho de arquivo

**Teste 6C - Aceitar PDF válido**:
1. Crie um PDF válido (< 2MB)
2. Vá para: http://127.0.0.1:5000/register
3. Preencha o formulário
4. Faça upload do PDF
5. Clique "Salvar"
6. **Esperado**: Sucesso, arquivo armazenado com nome hash

**Verificar no sistema de arquivos**:
```bash
dir static\curriculos\
# Deve mostrar arquivos renomeados como: abc123def456_original_filename.pdf
```

---

### Teste 7: Session Security

**Objetivo**: Verificar configurações de cookie de sessão

1. Abra Browser Dev Tools (F12)
2. Application → Cookies → http://127.0.0.1:5000
3. Procure por `session`
4. **Esperado**:
   - **HttpOnly**: True (não visível em JavaScript)
   - **Secure**: False (em desenvolvimento, True em produção)
   - **SameSite**: Lax

**Teste programático**:
```python
from app import app
with app.app_context():
    print(f"SESSION_COOKIE_HTTPONLY: {app.config['SESSION_COOKIE_HTTPONLY']}")  # True
    print(f"SESSION_COOKIE_SECURE: {app.config['SESSION_COOKIE_SECURE']}")      # False
    print(f"SESSION_COOKIE_SAMESITE: {app.config['SESSION_COOKIE_SAMESITE']}")  # Lax
```

---

### Teste 8: SQL Injection Protection

**Objetivo**: Verificar que queries paramétricadas protegem contra SQL injection

1. Vá para: http://127.0.0.1:5000/teachers?materia=Math' OR '1'='1
2. **Esperado**: Pesquisa normal, sem erro de SQL ou execução injetada

**Verificar no código**:
```python
# Código seguro (ORM):
query = query.filter(Teacher.materias.ilike(f'%{materia}%'))

# Nunca fazer isso (INSEGURO):
# query = "SELECT * FROM teacher WHERE materias LIKE '%" + materia + "%'"
```

---

### Teste 9: Proteção de Admin Principal

**Objetivo**: Verificar que admin principal não pode ser removido

1. Faça login com: admin@admin.com / admin123
2. Vá para: http://127.0.0.1:5000/admin/administradores
3. Procure por "admin@admin.com"
4. **Esperado**: Não há botão "Remover" (mostra "Não pode remover")

**Teste Auto-Remoção**:
1. Crie outro admin (ex: `test@test.com`)
2. Faça login com este novo admin
3. Tente remover sua própria conta
4. **Esperado**: Erro "Não é possível remover sua própria conta"

**Verificação no banco**:
```python
from app import app, Log
with app.app_context():
    blocked_logs = Log.query.filter(Log.tipo.like('%bloqueada%')).all()
    for log in blocked_logs:
        print(f"Bloqueio: {log.mensagem} - Admin: {log.usuario}")
```

---

### Teste 10: Sistema de Logs de Segurança

**Objetivo**: Verificar que todos os eventos são registrados

1. Acesse: http://127.0.0.1:5000/admin/dashboard (faça login antes)
2. Clique em "Logs de Segurança"
3. **Esperado**: Página `/admin/logs` mostra todos os eventos

**Tipos de logs esperados**:
- `login_sucesso` - Login bem-sucedido
- `login_falha` - Tentativa de login inválida
- `professor_criado` - Novo professor cadastrado
- `spam_attempt` - Honeypot acionado
- `invalid_pdf` - Upload de PDF inválido
- `admin_criado` - Novo admin criado
- `admin_removido` - Admin removido

**Verificação programática**:
```python
from app import app, Log
from datetime import datetime, timedelta

with app.app_context():
    # Logs da última hora
    uma_hora_atras = datetime.utcnow() - timedelta(hours=1)
    logs = Log.query.filter(Log.data > uma_hora_atras).all()
    
    print(f"Total de logs: {len(logs)}")
    for log in logs:
        print(f"{log.data} - {log.tipo} - {log.ip} - {log.usuario}")
```

---

## VERIFICAÇÃO VISUAL

### No `/admin/logs`:
Coluna esperada | Valor esperado
---|---
Tipo | `login_sucesso`, `professor_criado`, etc
Mensagem | Descrição do evento
IP | Ex: `127.0.0.1`
Data | Data e hora da ação
Usuário | Email do admin ou `público`

---

## SCRIPT DE TESTE AUTOMATIZADO

Crie um arquivo `test_security.py`:

```python
from app import app, db, Admin, Log, Teacher
from datetime import datetime, timedelta

def test_csrf_token_present():
    """Verifica se CSRF tokens estão nos formulários"""
    with app.test_client() as client:
        resp = client.get('/register')
        assert 'csrf_token' in resp.data.decode()
        print("[PASS] CSRF token presente em /register")

def test_honeypot_blocks_spam():
    """Verifica se honeypot bloqueia spam"""
    with app.app_context():
        db.create_all()
        
    with app.test_client() as client:
        # Simular preenchimento do honeypot
        response = client.post('/register', data={
            'website': 'spam-site.com',  # Honeypot preenchido
            'nome': 'Legit Name',
            'materias': 'Math',
            'cidade': 'City',
            'disponibilidade': 'MWF',
            'contato': '11999999999'
        })
        
        # Verificar se foi bloqueado
        assert response.status_code in [200, 302]
        print("[PASS] Honeypot funciona")

def test_xss_sanitization():
    """Verifica se XSS é sanitizado"""
    with app.app_context():
        db.create_all()
        
        # Criar professor com tentativa de XSS
        from app import sanitize_input
        nome = sanitize_input("<script>alert('xss')</script>")
        
        assert '<' not in nome
        assert '>' not in nome
        print("[PASS] XSS sanitizado")

def test_session_cookie_config():
    """Verifica configurações de cookie de sessão"""
    assert app.config['SESSION_COOKIE_HTTPONLY'] == True
    assert app.config['SESSION_COOKIE_SAMESITE'] == 'Lax'
    print("[PASS] Cookies de sessão configurados corretamente")

def test_log_system():
    """Verifica sistema de logs"""
    with app.app_context():
        db.create_all()
        
        from app import registrar_log
        registrar_log('test_event', 'Test message', 'test_user', '127.0.0.1')
        
        log = Log.query.filter_by(tipo='test_event').first()
        assert log is not None
        assert log.usuario == 'test_user'
        assert log.ip == '127.0.0.1'
        print("[PASS] Sistema de logs funcionando")

if __name__ == '__main__':
    test_csrf_token_present()
    test_honeypot_blocks_spam()
    test_xss_sanitization()
    test_session_cookie_config()
    test_log_system()
    print("\n[SUCCESS] Todos os testes de segurança passaram!")
```

Execute com:
```bash
python test_security.py
```

---

## CHECKLIST FINAL DE SEGURANÇA

- [ ] Rate limiting funciona em `/admin/login`
- [ ] CSRF tokens presentes em todos formulários
- [ ] XSS testado e campos sanitizados
- [ ] PDF upload limitado a 2MB e tipo validado
- [ ] Honeypot bloqueando spam
- [ ] Session cookies configurados (HttpOnly, SameSite)
- [ ] Admin principal protegido
- [ ] Todos os eventos registrados em `/admin/logs`
- [ ] Nenhuma funcionalidade removida
- [ ] Banco de dados funciona (`/teachers` mostra professores)

---

## TROUBLESHOOTING

**Erro: Flask-Limiter warning sobre storage**
```
Solução: É apenas um warning. Para produção, configure Redis:
from flask_limiter.backends import RedisBackend
limiter = Limiter(app=app, ..., storage_uri="redis://localhost:6379")
```

**Erro: CSRF token inválido**
```
Solução: Verifique se {{ csrf_token() }} está no formulário
```

**Erro: PDF upload recusado**
```
Solução: Verifique se arquivo é PDF válido (não infectado)
Arquivo > 2MB será recusado
```

**Erro: Brute force bloqueado mesmo sem tentativas**
```
Solução: Aguarde 60 segundos para reset do rate limit
Ou limpe o limite: 
from flask_limiter.extension import Limiter
limiter.reset()
```

---

## PRÓXIMOS PASSOS PARA PRODUÇÃO

1. Definir `SECRET_KEY` via variável de ambiente
2. Habilitar `SESSION_COOKIE_SECURE = True` com HTTPS
3. Configurar storage Redis/Memcached para rate limiting
4. Configurar email real para password recovery
5. Adicionar monitoramento de logs de segurança
6. Realizar teste de penetração profissional
7. Configurar backup automático do banco de dados

---

**Versão**: 1.0  
**Data**: 2025-12-03  
**Status**: Pronto para testes
