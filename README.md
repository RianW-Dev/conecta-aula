# Conecta Aula — MVP

Este projeto é um MVP para conectar professores entre si (substituição e colaboração). Implementado com Python + Flask e SQLite.

Requisitos
- Python 3.8+ instalado

Instalação e execução

No Linux/macOS
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

No Windows (PowerShell)
```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Depois de iniciar, abra `http://127.0.0.1:5000/` no navegador.

Estrutura
- `app.py` — servidor Flask e modelo
- `teachers.db` — banco SQLite (é criado automaticamente na primeira execução)
- `templates/` — HTML Jinja2
- `static/` — CSS e JS
- `requirements.txt` — dependências

Funcionalidades
- Cadastrar professor
- Listar professores com filtros por matéria, cidade e modalidade
- Perfil individual com botão para contato via WhatsApp/Telegram
