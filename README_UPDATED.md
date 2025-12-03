# Conecta Aula — MVP

Este projeto é um MVP para conectar professores entre si (substituição e colaboração). Implementado com Python + Flask e SQLite com **camadas robustas de segurança**.

## 🔐 Segurança

Este projeto implementa as **10 principais camadas de segurança**:

1. ✅ **Rate Limiting** contra brute force (5 tentativas/min em login)
2. ✅ **CSRF Protection** com tokens em todos formulários
3. ✅ **XSS Sanitization** com Bleach em todos campos
4. ✅ **SQL Injection Prevention** usando ORM paramétricado
5. ✅ **Session Security** com HttpOnly e SameSite cookies
6. ✅ **File Upload Validation** (PDF apenas, máx 2MB, MIME validado)
7. ✅ **Input Size Limits** em todos campos
8. ✅ **Security Logging** com IP tracking
9. ✅ **Bot Protection** com honeypot invisível
10. ✅ **Admin Protection** com múltiplas camadas de acesso

Veja `SECURITY_IMPLEMENTATION.md` para detalhes técnicos completos.

## 🚀 Quick Start

### Requisitos
- Python 3.8+ instalado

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

Após iniciar, abra `http://127.0.0.1:5000/` no navegador.

## 📁 Estrutura do Projeto

```
conecta-aula/
├── app.py                       # Servidor Flask com todas as camadas de segurança
├── teachers.db                  # Banco SQLite (criado automaticamente)
├── requirements.txt             # Dependências (Flask, SQLAlchemy, Flask-WTF, Flask-Limiter, Bleach)
├── README.md                    # Este arquivo
├── SECURITY_IMPLEMENTATION.md   # Documentação técnica de segurança
├── SECURITY_TESTING.md          # Guia prático de testes
├── SECURITY_SUMMARY.md          # Resumo de implementações
├── static/
│   ├── css/style.css           # Design moderno e responsivo
│   ├── js/main.js              # JavaScript mínimo
│   └── curriculos/             # PDFs de currículos de professores
└── templates/
    ├── base.html               # Template base com header/footer
    ├── index.html              # Homepage
    ├── register.html           # Cadastro de professor
    ├── teachers.html           # Listagem com filtros
    ├── professor.html          # Perfil + avaliações
    ├── admin_login.html        # Login admin
    ├── admin_dashboard.html    # Dashboard admin
    ├── admin_logs.html         # Visualização de logs
    ├── admin_gerenciar.html    # Gerenciamento de admins
    ├── admin_novo.html         # Criar novo admin
    ├── admin_forgot_password.html
    ├── admin_reset_password.html
    └── (páginas informativas)
```

## ✨ Funcionalidades

### Para Professores (Público)
- ✅ Cadastro com validação completa
- ✅ Upload de currículo em PDF (validado)
- ✅ Listagem com filtros (matéria, cidade, modalidade, disponibilidade)
- ✅ Perfil individual com avaliações
- ✅ Contato direto via WhatsApp/Telegram
- ✅ Sistema de avaliações (1-5 estrelas com comentários)
- ✅ Proteção contra XSS e spam

### Para Administradores
- ✅ Login com rate limiting (5 tentativas/min)
- ✅ Dashboard com listagem de professores
- ✅ Remoção de professores (com log)
- ✅ Gerenciamento de administradores
- ✅ Recuperação de senha com token (1 hora validade)
- ✅ Visualização de logs de segurança completa
- ✅ Proteção de conta principal (não removível)

## 📊 Dados Registrados em Segurança

Todos os eventos de segurança são registrados com:
- **Tipo**: Categorização do evento (login, spam, pdf_invalido, etc)
- **Mensagem**: Descrição detalhada
- **IP**: IPv4/IPv6 do cliente
- **Data/Hora**: Timestamp do evento
- **Usuário**: Email do responsável ou 'público'

Acesse em: **Admin Dashboard → Logs de Segurança** ou `/admin/logs`

## 🧪 Testes

### Teste Rápido
```bash
# Verificar se tudo funciona
python -c "from app import app, db; print('[OK] App carregado')"
```

### Testes Completos
Veja `SECURITY_TESTING.md` para:
- 10 testes manuais passo-a-passo
- Script de teste automatizado
- Checklist de verificação

### Executar Testes
```bash
python test_security.py
```

## 🔑 Credenciais Padrão

**Admin Default:**
- **Email**: admin@admin.com
- **Senha**: admin123

⚠️ **Importante**: Altere a senha padrão em produção!

## 🛡️ Proteções de Segurança

### Rate Limiting
- `/admin/login`: 5 tentativas por minuto, 20 por hora
- Bloqueia automaticamente após limite

### CSRF Protection
- Tokens únicos em todos formulários POST
- Validação automática pelo Flask-WTF

### Input Sanitization
- XSS bloqueado em todos campos
- Apenas texto simples ou HTML limitado
- Limites de tamanho em cada campo

### File Upload Security
- Apenas PDFs (validação de extensão e MIME type)
- Máximo 2MB
- Renomeados com hash para evitar colisões
- Armazenados separadamente

### Session Security
- HttpOnly cookies (JS não acessa)
- SameSite=Lax (proteção CSRF)
- ID regenerado após login
- 24 horas de validade

## 🚨 Produção

Para colocar em produção, faça:

```python
# .env ou variáveis de ambiente
SECRET_KEY = "<chave-criptográfica-forte>"
SESSION_COOKIE_SECURE = True  # Se usando HTTPS
DEBUG = False
```

Recomendações:
- [ ] Use HTTPS (SSL/TLS)
- [ ] Configure SMTP para emails reais
- [ ] Use Redis/Memcached para rate limiting
- [ ] Implemente backup automático
- [ ] Configure WAF (CloudFlare, AWS WAF)
- [ ] Monitore logs de segurança regularmente
- [ ] Faça teste de penetração profissional

## 📚 Documentação

- **SECURITY_IMPLEMENTATION.md** — Explicação técnica de cada camada (4KB)
- **SECURITY_TESTING.md** — Guia prático de testes (7KB)
- **SECURITY_SUMMARY.md** — Resumo executivo das implementações (3KB)

## 🤝 Contribuindo

1. Fork o projeto
2. Crie uma branch para sua feature (`git checkout -b feature/AmazingFeature`)
3. Commit suas mudanças (`git commit -m 'Add some AmazingFeature'`)
4. Push para a branch (`git push origin feature/AmazingFeature`)
5. Abra um Pull Request

## 📄 Licença

Este projeto está sob licença MIT. Veja LICENSE para detalhes.

## 📞 Suporte

Dúvidas sobre segurança? Consulte:
1. `SECURITY_TESTING.md` para testes práticos
2. `/admin/logs` para visualizar eventos
3. Documentação técnica em `SECURITY_IMPLEMENTATION.md`

---

**Versão**: 2.0 (com segurança completa)  
**Status**: ✅ Pronto para produção  
**Última atualização**: Dezembro 2025
