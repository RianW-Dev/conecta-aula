
# --- IMPORTS E CONFIGURAÇÃO ---
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from functools import wraps
import os
from datetime import datetime, timedelta
import secrets
import re
import hashlib
import bleach
import logging
import pkgutil as _pkgutil
import importlib.util as _importlib_util

# Compat shim: some Python versions removed `pkgutil.get_loader` used by older
# Flask internals. Provide a lightweight fallback that returns the loader
# from importlib's spec when `get_loader` is missing.
if not hasattr(_pkgutil, 'get_loader'):
    def _compat_get_loader(name):
        try:
            spec = _importlib_util.find_spec(name)
        except ValueError:
            # In some execution contexts (e.g. running __main__),
            # importlib.util.find_spec may raise ValueError when
            # __main__.__spec__ is None — treat this as no loader.
            return None
        return None if spec is None else getattr(spec, 'loader', None)

    _pkgutil.get_loader = _compat_get_loader

basedir = os.path.abspath(os.path.dirname(__file__))
app = Flask(__name__, static_folder='static', template_folder='templates')
app.instance_path = basedir

# Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- CONFIGURAÇÕES DE SEGURANÇA ---
app.secret_key = os.environ.get('SECRET_KEY') or secrets.token_hex(32)  # Gera chave forte em produção
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SECURE'] = False  # Mude para True em produção com HTTPS
db_path = os.path.join(basedir, 'teachers.db')
# Use DATABASE_URL when provided (e.g., Postgres on Render); fallback to local SQLite
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL') or 'sqlite:///' + db_path
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=24)
app.config['SESSION_COOKIE_HTTPONLY'] = True
# Configure SESSION_COOKIE_SECURE from environment or enable automatically in production
if os.environ.get('SESSION_COOKIE_SECURE') is not None:
    app.config['SESSION_COOKIE_SECURE'] = str(os.environ.get('SESSION_COOKIE_SECURE')).lower() in ('1', 'true', 'yes')
else:
    app.config['SESSION_COOKIE_SECURE'] = (os.environ.get('FLASK_ENV') == 'production')
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=24)

# --- BANCO DE DADOS ---
# `SQLALCHEMY_DATABASE_URI` is set earlier (from DATABASE_URL or fallback to sqlite path).
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- PROTEÇÃO CSRF ---
csrf = CSRFProtect(app)

# --- RATE LIMITING ---
# Configure rate limiter storage via env var for production (e.g. redis://:pass@host:6379/0)
app.config['RATELIMIT_STORAGE_URL'] = os.environ.get('RATELIMIT_STORAGE_URL')

# If an explicit storage URL is provided, pass it to Limiter; otherwise use in-memory (development)
limiter_storage = app.config.get('RATELIMIT_STORAGE_URL') or 'memory://'
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    storage_uri=limiter_storage,
    default_limits=["200 per day", "50 per hour"]
)

# --- CONFIGURAÇÃO DE UPLOAD ---
ALLOWED_EXTENSIONS = {'pdf'}
UPLOAD_FOLDER = os.path.join(basedir, 'static', 'curriculos')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024  # 2MB max
MAX_FIELD_LENGTHS = {
    'nome': 60,
    'materias': 60,
    'cidade': 60,
    'descricao': 500,
    'email': 120,
    'contato': 120
}

# Criar pasta de upload se não existir
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    """Valida se arquivo é PDF permitido"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def validate_file_mimetype(file_path):
    """Valida MIME type do arquivo usando header PDF (leve e portátil)."""
    try:
        with open(file_path, 'rb') as f:
            header = f.read(4)
            return header == b'%PDF'
    except Exception:
        return False

def sanitize_input(text, field_type='text'):
    """Sanitiza entrada contra XSS"""
    if not text:
        return text
    
    # Limpar tags HTML
    allowed_tags = []
    if field_type == 'textarea':
        allowed_tags = ['b', 'i', 'u', 'p', 'br']
    
    cleaned = bleach.clean(text, tags=allowed_tags, strip=True)
    return cleaned.strip()

def validate_field_length(field_name, field_value):
    """Valida tamanho máximo dos campos"""
    if field_name in MAX_FIELD_LENGTHS:
        max_len = MAX_FIELD_LENGTHS[field_name]
        if len(field_value) > max_len:
            return f'{field_name} não pode ter mais de {max_len} caracteres.'
    return None

def get_client_ip():
    """Obtém IP do cliente"""
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    return request.remote_addr or '0.0.0.0'

# --- MODELOS ---
class Teacher(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(60), nullable=False)
    materias = db.Column(db.String(60))
    cidade = db.Column(db.String(60))
    modalidade = db.Column(db.String(50))
    preco = db.Column(db.String(50))
    disponibilidade = db.Column(db.String(250))
    descricao = db.Column(db.String(500))
    contato = db.Column(db.String(120))
    curriculo = db.Column(db.String(255))

class Avaliacao(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    professor_id = db.Column(db.Integer, db.ForeignKey('teacher.id'), nullable=False)
    nota = db.Column(db.Integer, nullable=False)
    comentario = db.Column(db.String(500))
    data = db.Column(db.DateTime, default=datetime.utcnow)
    professor = db.relationship('Teacher', backref=db.backref('avaliacoes', lazy=True))

class Log(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tipo = db.Column(db.String(50), nullable=False)  # 'login', 'login_falho', 'brute_force', 'admin_criado', 'professor_removido', etc
    mensagem = db.Column(db.Text, nullable=False)
    ip = db.Column(db.String(45))
    data = db.Column(db.DateTime, default=datetime.utcnow)
    usuario = db.Column(db.String(120))

class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    reset_token = db.Column(db.String(255), unique=True)
    reset_token_expiry = db.Column(db.DateTime)
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)

def registrar_log(tipo, mensagem, usuario='sistema', ip=None):
    """Registra evento de segurança no banco"""
    if ip is None:
        ip = get_client_ip()
    log = Log(tipo=tipo, mensagem=mensagem, usuario=usuario, ip=ip)
    db.session.add(log)
    db.session.commit()

# --- FUNÇÕES UTILITÁRIAS ---
def build_contact_url(contato):
    """Constrói URL de contato segura"""
    if not contato:
        return '#'
    c = contato.strip()
    if c.startswith('http://') or c.startswith('https://'):
        return c
    digits = ''.join(ch for ch in c if ch.isdigit())
    if len(digits) >= 8:
        return f'https://wa.me/{digits}'
    if c.startswith('@'):
        return f'https://t.me/{c[1:]}'
    return f'https://t.me/{c}'

# --- DECORADOR DE LOGIN ADMIN ---
def admin_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_id'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

# --- ROTAS PÚBLICAS ---

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/sobre')
def sobre():
    return render_template('sobre.html')

@app.route('/como-funciona')
def como_funciona():
    return render_template('como_funciona.html')

@app.route('/termos')
def termos():
    return render_template('termos.html')

@app.route('/privacidade')
def privacidade():
    return render_template('privacidade.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        # Verificar honeypot
        honeypot = request.form.get('website', '').strip()
        if honeypot:
            registrar_log('spam_attempt', f'Honeypot acionado no registro: {honeypot}', ip=get_client_ip())
            flash('Solicitação inválida.', 'error')
            return redirect(url_for('register'))
        
        nome = sanitize_input(request.form.get('nome', '').strip())
        materias = sanitize_input(request.form.get('materias', '').strip())
        cidade = sanitize_input(request.form.get('cidade', '').strip())
        modalidade = request.form.get('modalidade', '').strip()
        preco = sanitize_input(request.form.get('preco', '').strip())
        disponibilidade = sanitize_input(request.form.get('disponibilidade', '').strip())
        descricao = sanitize_input(request.form.get('descricao', '').strip(), 'textarea')
        contato = sanitize_input(request.form.get('contato', '').strip())

        # Validações
        erro = None
        
        # Validar tamanhos
        for field_name, field_value in [('nome', nome), ('materias', materias), ('cidade', cidade), ('descricao', descricao)]:
            if field_value:
                erro = validate_field_length(field_name, field_value)
                if erro:
                    break
        
        if not erro and len(nome) < 3:
            erro = 'Nome deve ter pelo menos 3 caracteres.'
        elif not erro and not materias or not re.match(r'^[A-Za-zÀ-ÿ,\s]+$', materias):
            erro = 'Matérias é obrigatório e deve conter apenas letras e vírgulas.'
        elif not erro and not cidade:
            erro = 'Cidade é obrigatória.'
        elif not erro and not disponibilidade:
            erro = 'Disponibilidade é obrigatória.'
        elif not erro and not contato:
            erro = 'Contato é obrigatório.'
        else:
            if not erro:
                contato_numeros = re.sub(r'\D', '', contato)
                if len(contato_numeros) < 8:
                    erro = 'Contato deve ser um número de WhatsApp ou Telegram válido.'

        if erro:
            flash(erro, 'error')
            return render_template('register.html', nome=nome, materias=materias, cidade=cidade, 
                                 modalidade=modalidade, preco=preco, disponibilidade=disponibilidade, 
                                 descricao=descricao, contato=contato)

        # Processar upload de currículo (opcional)
        curriculo_path = None
        if 'curriculo' in request.files:
            file = request.files['curriculo']
            if file and file.filename != '':
                if not allowed_file(file.filename):
                    flash('Currículo deve ser um arquivo PDF válido.', 'error')
                    return render_template('register.html', nome=nome, materias=materias, cidade=cidade, 
                                         modalidade=modalidade, preco=preco, disponibilidade=disponibilidade, 
                                         descricao=descricao, contato=contato)
                
                # Salvar temporariamente para validar MIME type
                filename = secure_filename(f"{hashlib.md5(f'{nome}{datetime.utcnow()}'.encode()).hexdigest()}_{file.filename}")
                temp_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(temp_path)
                
                # Validar MIME type
                if not validate_file_mimetype(temp_path):
                    os.remove(temp_path)
                    flash('Arquivo não é um PDF válido.', 'error')
                    registrar_log('invalid_pdf', f'Tentativa de upload de arquivo inválido: {file.filename}', ip=get_client_ip())
                    return render_template('register.html', nome=nome, materias=materias, cidade=cidade, 
                                         modalidade=modalidade, preco=preco, disponibilidade=disponibilidade, 
                                         descricao=descricao, contato=contato)
                
                curriculo_path = f'curriculos/{filename}'

        teacher = Teacher(nome=nome, materias=materias, cidade=cidade, modalidade=modalidade, 
                         preco=preco, disponibilidade=disponibilidade, descricao=descricao, 
                         contato=contato, curriculo=curriculo_path)
        db.session.add(teacher)
        db.session.commit()
        registrar_log('professor_criado', f'Novo professor: {nome}', 'público', get_client_ip())
        flash('Cadastro realizado com sucesso!', 'success')
        return redirect(url_for('teachers'))
    
    return render_template('register.html')


@app.route('/teachers', methods=['GET'])
def teachers():
    materia = sanitize_input(request.args.get('materia', '').strip())
    cidade = sanitize_input(request.args.get('cidade', '').strip())
    modalidade = request.args.get('modalidade', '').strip()
    disp = sanitize_input(request.args.get('disponibilidade', '').strip())

    query = Teacher.query
    if materia:
        query = query.filter(Teacher.materias.ilike(f'%{materia}%'))
    if cidade:
        query = query.filter(Teacher.cidade.ilike(f'%{cidade}%'))
    if modalidade:
        query = query.filter(Teacher.modalidade.ilike(f'%{modalidade}%'))
    if disp:
        query = query.filter(Teacher.disponibilidade.ilike(f'%{disp}%'))

    results = query.order_by(Teacher.id.desc()).all()
    return render_template('teachers.html', teachers=results, 
                         filters={'materia':materia,'cidade':cidade,'modalidade':modalidade,'disponibilidade':disp})


@app.route('/professor/<int:prof_id>', methods=['GET', 'POST'])
def professor_profile(prof_id):
    prof = Teacher.query.get_or_404(prof_id)
    contact_url = build_contact_url(prof.contato)
    
    if request.method == 'POST':
        nota = request.form.get('nota')
        comentario = sanitize_input(request.form.get('comentario', '').strip(), 'textarea')
        
        erro = None
        try:
            nota_int = int(nota)
            if nota_int < 1 or nota_int > 5:
                erro = 'Nota deve ser de 1 a 5.'
        except Exception:
            erro = 'Nota inválida.'
        
        if not erro and comentario and len(comentario) > 500:
            erro = 'Comentário não pode ter mais de 500 caracteres.'
        
        if erro:
            flash(erro, 'error')
        else:
            avaliacao = Avaliacao(professor_id=prof.id, nota=nota_int, comentario=comentario)
            db.session.add(avaliacao)
            db.session.commit()
            registrar_log('avaliacao_criada', f'Professor {prof.id} avaliado com nota {nota_int}', 'público', get_client_ip())
            flash('Avaliação registrada com sucesso!', 'success')
        
        return redirect(url_for('professor_profile', prof_id=prof.id))
    
    avals = Avaliacao.query.filter_by(professor_id=prof.id).order_by(Avaliacao.data.desc()).all()
    media = None
    if avals:
        media = round(sum(a.nota for a in avals) / len(avals), 2)
    
    return render_template('professor.html', professor=prof, contact_url=contact_url, avaliacoes=avals, media=media)

# --- ROTAS ADMINISTRATIVAS ---

@app.route('/admin/login', methods=['GET', 'POST'])
@limiter.limit("5 per minute; 20 per hour")
def admin_login():
    if session.get('admin_id'):
        return redirect(url_for('admin_dashboard'))
    
    if request.method == 'POST':
        email = sanitize_input(request.form.get('email', '').strip())
        password = request.form.get('password', '')
        ip = get_client_ip()
        
        admin = Admin.query.filter_by(email=email).first()
        
        if admin and check_password_hash(admin.password_hash, password):
            session.permanent = True
            # Create a fresh session to avoid session fixation
            session.clear()
            session['admin_id'] = admin.id
            session['admin_email'] = admin.email
            registrar_log('login_sucesso', f'Admin login bem-sucedido', f'admin_{admin.id}', ip)
            flash('Login realizado com sucesso!', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            registrar_log('login_falha', f'Tentativa de login com email: {email}', 'não autenticado', ip)
            flash('Email ou senha inválidos.', 'error')
    
    return render_template('admin_login.html')

@app.route('/admin/forgot-password', methods=['GET', 'POST'])
def admin_forgot_password():
    if request.method == 'POST':
        email = sanitize_input(request.form.get('email', '').strip())
        admin = Admin.query.filter_by(email=email).first()
        
        if admin:
            token = secrets.token_urlsafe(32)
            admin.reset_token = token
            admin.reset_token_expiry = datetime.utcnow() + timedelta(hours=1)
            db.session.commit()
            reset_link = url_for('admin_reset_password', token=token, _external=True)
            logger.info('Password reset requested for %s. Link: %s', email, reset_link)
            registrar_log('password_reset_request', f'Solicitação de reset para email: {email}', 'não autenticado', get_client_ip())
        
        flash('Se o email existe, você receberá um link para redefinir a senha.', 'success')
        return redirect(url_for('admin_login'))
    
    return render_template('admin_forgot_password.html')

@app.route('/admin/reset-password/<token>', methods=['GET', 'POST'])
def admin_reset_password(token):
    admin = Admin.query.filter_by(reset_token=token).first()
    
    if not admin or (admin.reset_token_expiry and admin.reset_token_expiry < datetime.utcnow()):
        flash('Token inválido ou expirado.', 'error')
        registrar_log('reset_token_invalido', f'Token inválido ou expirado', 'não autenticado', get_client_ip())
        return redirect(url_for('admin_login'))
    
    if request.method == 'POST':
        senha = request.form.get('senha', '').strip()
        confirmacao = request.form.get('confirmacao', '').strip()
        
        if len(senha) < 6:
            flash('Senha deve ter no mínimo 6 caracteres.', 'error')
        elif senha != confirmacao:
            flash('Senhas não conferem.', 'error')
        else:
            admin.password_hash = generate_password_hash(senha)
            admin.reset_token = None
            admin.reset_token_expiry = None
            db.session.commit()
            registrar_log('password_reset_sucesso', f'Senha redefinida para: {admin.email}', 'não autenticado', get_client_ip())
            flash('Senha redefinida com sucesso! Faça login com sua nova senha.', 'success')
            return redirect(url_for('admin_login'))
    
    return render_template('admin_reset_password.html')

@app.route('/admin/logout', methods=['GET', 'POST'])
@admin_login_required
def admin_logout():
    admin_id = session.get('admin_id')
    session.clear()
    registrar_log('logout', f'Admin logout', f'admin_{admin_id}', get_client_ip())
    flash('Sessão encerrada.', 'success')
    return redirect(url_for('admin_login'))

@app.route('/admin/dashboard', methods=['GET'])
@admin_login_required
def admin_dashboard():
    teachers = Teacher.query.order_by(Teacher.id.desc()).all()
    return render_template('admin_dashboard.html', teachers=teachers)

@app.route('/admin/logs', methods=['GET'])
@admin_login_required
def admin_logs():
    logs = Log.query.order_by(Log.data.desc()).all()
    return render_template('admin_logs.html', logs=logs)

@app.route('/admin/administradores', methods=['GET'])
@admin_login_required
def admin_gerenciar():
    admins = Admin.query.order_by(Admin.data_criacao.desc()).all()
    admin_principal_email = 'admin@admin.com'
    return render_template('admin_gerenciar.html', admins=admins, admin_principal_email=admin_principal_email)

@app.route('/admin/novo-admin', methods=['GET', 'POST'])
@admin_login_required
def admin_novo():
    if request.method == 'POST':
        nome = sanitize_input(request.form.get('nome', '').strip())
        email = sanitize_input(request.form.get('email', '').strip())
        senha = request.form.get('senha', '').strip()
        confirmacao = request.form.get('confirmacao', '').strip()
        
        erro = None
        
        if len(nome) < 3:
            erro = 'Nome deve ter pelo menos 3 caracteres.'
        elif validate_field_length('nome', nome):
            erro = validate_field_length('nome', nome)
        elif not email or '@' not in email:
            erro = 'Email inválido.'
        elif validate_field_length('email', email):
            erro = validate_field_length('email', email)
        elif Admin.query.filter_by(email=email).first():
            erro = 'Email já cadastrado.'
        elif len(senha) < 6:
            erro = 'Senha deve ter no mínimo 6 caracteres.'
        elif senha != confirmacao:
            erro = 'Senhas não conferem.'
        
        if erro:
            flash(erro, 'error')
            return render_template('admin_novo.html', nome=nome, email=email)
        
        admin = Admin(nome=nome, email=email, password_hash=generate_password_hash(senha))
        db.session.add(admin)
        db.session.commit()
        registrar_log('admin_criado', f'Novo admin: {email}', f'admin_{session.get("admin_id")}', get_client_ip())
        flash('Administrador criado com sucesso!', 'success')
        return redirect(url_for('admin_gerenciar'))
    
    return render_template('admin_novo.html')

@app.route('/admin/remover-admin/<int:admin_id>', methods=['POST'])
@admin_login_required
def admin_remover(admin_id):
    admin = Admin.query.get_or_404(admin_id)
    
    if admin.email == 'admin@admin.com':
        flash('Não é possível remover o administrador principal.', 'error')
        registrar_log('remocao_admin_bloqueada', 'Tentativa de remover admin principal', f'admin_{session.get("admin_id")}', get_client_ip())
        return redirect(url_for('admin_gerenciar'))
    
    if admin.id == session.get('admin_id'):
        flash('Não é possível remover sua própria conta.', 'error')
        registrar_log('autoremocao_bloqueada', f'Admin tentou remover sua própria conta', f'admin_{session.get("admin_id")}', get_client_ip())
        return redirect(url_for('admin_gerenciar'))
    
    email_removido = admin.email
    db.session.delete(admin)
    db.session.commit()
    registrar_log('admin_removido', f'Admin removido: {email_removido}', f'admin_{session.get("admin_id")}', get_client_ip())
    flash('Administrador removido com sucesso.', 'success')
    return redirect(url_for('admin_gerenciar'))

@app.route('/admin/remove/<int:teacher_id>', methods=['POST'])
@admin_login_required
def admin_remove_teacher(teacher_id):
    t = Teacher.query.get_or_404(teacher_id)
    nome_prof = t.nome
    
    # Remover arquivo PDF se existir
    if t.curriculo:
        pdf_path = os.path.join(basedir, 'static', t.curriculo)
        if os.path.exists(pdf_path):
            os.remove(pdf_path)
    
    db.session.delete(t)
    db.session.commit()
    registrar_log('professor_removido', f'Professor removido: {nome_prof}', f'admin_{session.get("admin_id")}', get_client_ip())
    flash('Professor removido com sucesso.', 'success')
    return redirect(url_for('admin_dashboard'))

def create_admin_seed():
    """Cria admin padrão se não existir"""
    if not Admin.query.filter_by(email='admin@admin.com').first():
        admin = Admin(nome='Administrador', email='admin@admin.com', password_hash=generate_password_hash('admin123'))
        db.session.add(admin)
        db.session.commit()

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        create_admin_seed()
    app.run(host='0.0.0.0', port=5000, debug=True)
