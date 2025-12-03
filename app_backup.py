
# --- IMPORTS E CONFIGURAÇÃO ---
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from functools import wraps
import os
from datetime import datetime, timedelta
import secrets

basedir = os.path.abspath(os.path.dirname(__file__))
app = Flask(__name__, static_folder='static', template_folder='templates', instance_path=basedir)
app.instance_path = basedir
db_path = os.path.join(basedir, 'teachers.db')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + db_path
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = 'umasecretkeysegura'  # Troque em produção
db = SQLAlchemy(app)

# Configuração para upload de arquivos
ALLOWED_EXTENSIONS = {'pdf'}
UPLOAD_FOLDER = os.path.join(basedir, 'static', 'curriculos')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024  # 10MB max

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# --- MODELOS ---
# --- MODELOS ---
class Teacher(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    materias = db.Column(db.String(250))
    cidade = db.Column(db.String(120))
    modalidade = db.Column(db.String(50))
    preco = db.Column(db.String(50))
    disponibilidade = db.Column(db.String(250))
    descricao = db.Column(db.Text)
    contato = db.Column(db.String(120))
    curriculo = db.Column(db.String(255))  # Caminho para o arquivo PDF

# Avaliação de professor
from datetime import datetime
class Avaliacao(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    professor_id = db.Column(db.Integer, db.ForeignKey('teacher.id'), nullable=False)
    nota = db.Column(db.Integer, nullable=False)
    comentario = db.Column(db.Text)
    data = db.Column(db.DateTime, default=datetime.utcnow)
    professor = db.relationship('Teacher', backref=db.backref('avaliacoes', lazy=True))

# Logs do sistema
class Log(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    acao = db.Column(db.String(255), nullable=False)
    data = db.Column(db.DateTime, default=datetime.utcnow)
    usuario = db.Column(db.String(120))

# Função auxiliar para salvar logs
def registrar_log(acao, usuario='sistema'):
    log = Log(acao=acao, usuario=usuario)
    db.session.add(log)
    db.session.commit()
    data = db.Column(db.DateTime, default=datetime.utcnow)
    professor = db.relationship('Teacher', backref=db.backref('avaliacoes', lazy=True))

class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    reset_token = db.Column(db.String(255), unique=True)
    reset_token_expiry = db.Column(db.DateTime)
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)

# --- FUNÇÕES UTILITÁRIAS ---
def build_contact_url(contato):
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



def build_contact_url(contato):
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

import re

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        materias = request.form.get('materias', '').strip()
        cidade = request.form.get('cidade', '').strip()
        modalidade = request.form.get('modalidade', '').strip()
        preco = request.form.get('preco', '').strip()
        disponibilidade = request.form.get('disponibilidade', '').strip()
        descricao = request.form.get('descricao', '').strip()
        contato = request.form.get('contato', '').strip()

        # Validações
        erro = None
        if len(nome) < 3:
            erro = 'Nome deve ter pelo menos 3 caracteres.'
        elif not materias or not re.match(r'^[A-Za-zÀ-ÿ,\s]+$', materias):
            erro = 'Matérias é obrigatório e deve conter apenas letras e vírgulas.'
        elif not cidade:
            erro = 'Cidade é obrigatória.'
        elif not disponibilidade:
            erro = 'Disponibilidade é obrigatória.'
        elif not contato:
            erro = 'Contato é obrigatório.'
        else:
            # Aceita números com ou sem +, espaços, parênteses, traços
            contato_numeros = re.sub(r'\D', '', contato)
            if len(contato_numeros) < 8:
                erro = 'Contato deve ser um número de WhatsApp ou Telegram válido.'

        if erro:
            flash(erro, 'error')
            return render_template('register.html', nome=nome, materias=materias, cidade=cidade, modalidade=modalidade, preco=preco, disponibilidade=disponibilidade, descricao=descricao, contato=contato)

        # Processar upload de currículo (opcional)
        curriculo_path = None
        if 'curriculo' in request.files:
            file = request.files['curriculo']
            if file and file.filename != '' and allowed_file(file.filename):
                filename = secure_filename(f"{nome.replace(' ', '_')}_{file.filename}")
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                curriculo_path = f'curriculos/{filename}'
            elif file and file.filename != '':
                flash('Currículo deve ser um arquivo PDF válido.', 'error')
                return render_template('register.html', nome=nome, materias=materias, cidade=cidade, modalidade=modalidade, preco=preco, disponibilidade=disponibilidade, descricao=descricao, contato=contato)

        teacher = Teacher(nome=nome, materias=materias, cidade=cidade, modalidade=modalidade, preco=preco, disponibilidade=disponibilidade, descricao=descricao, contato=contato, curriculo=curriculo_path)
        db.session.add(teacher)
        db.session.commit()
        registrar_log(f'Novo professor cadastrado: {nome}', 'público')
        flash('Cadastro realizado com sucesso!', 'success')
        return redirect(url_for('teachers'))
    return render_template('register.html')


@app.route('/teachers')
def teachers():
    materia = request.args.get('materia', '').strip()
    cidade = request.args.get('cidade', '').strip()
    modalidade = request.args.get('modalidade', '').strip()
    disp = request.args.get('disponibilidade', '').strip()

    query = Teacher.query
    if materia:
        query = query.filter(Teacher.materias.ilike(f'%{materia}%'))
    if cidade:
        query = query.filter(Teacher.cidade.ilike(f'%{cidade}%'))
    if modalidade:
        query = query.filter(Teacher.modalidade.ilike(f'%{modalidade}%'))
    if disp:
        # Busca por palavra-chave na disponibilidade
        query = query.filter(Teacher.disponibilidade.ilike(f'%{disp}%'))

    results = query.order_by(Teacher.id.desc()).all()
    return render_template('teachers.html', teachers=results, filters={'materia':materia,'cidade':cidade,'modalidade':modalidade,'disponibilidade':disp})


# Nova rota para página individual do professor

# Página individual do professor + avaliações
@app.route('/professor/<int:prof_id>', methods=['GET', 'POST'])
def professor_profile(prof_id):
    prof = Teacher.query.get_or_404(prof_id)
    contact_url = build_contact_url(prof.contato)
    # Avaliação: POST
    if request.method == 'POST':
        nota = request.form.get('nota')
        comentario = request.form.get('comentario', '').strip()
        erro = None
        try:
            nota_int = int(nota)
            if nota_int < 1 or nota_int > 5:
                erro = 'Nota deve ser de 1 a 5.'
        except Exception:
            erro = 'Nota inválida.'
        if erro:
            flash(erro, 'error')
        else:
            avaliacao = Avaliacao(professor_id=prof.id, nota=nota_int, comentario=comentario)
            db.session.add(avaliacao)
            db.session.commit()
            flash('Avaliação registrada com sucesso!', 'success')
        return redirect(url_for('professor_profile', prof_id=prof.id))
    # Média e avaliações
    avals = Avaliacao.query.filter_by(professor_id=prof.id).order_by(Avaliacao.data.desc()).all()
    media = None
    if avals:
        media = round(sum(a.nota for a in avals) / len(avals), 2)
    return render_template('professor.html', professor=prof, contact_url=contact_url, avaliacoes=avals, media=media)

# --- ROTAS ADMINISTRATIVAS ---
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if session.get('admin_id'):
        return redirect(url_for('admin_dashboard'))
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        admin = Admin.query.filter_by(email=email).first()
        if admin and check_password_hash(admin.password_hash, password):
            session['admin_id'] = admin.id
            flash('Login realizado com sucesso!', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Email ou senha inválidos.', 'error')
    return render_template('admin_login.html')

@app.route('/admin/forgot-password', methods=['GET', 'POST'])
def admin_forgot_password():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        admin = Admin.query.filter_by(email=email).first()
        if admin:
            token = secrets.token_urlsafe(32)
            admin.reset_token = token
            admin.reset_token_expiry = datetime.utcnow() + timedelta(hours=1)
            db.session.commit()
            reset_link = url_for('admin_reset_password', token=token, _external=True)
            print(f'\n[SIMULAÇÃO DE EMAIL]\nPara: {email}\nAssunto: Redefinir Senha\nLink: {reset_link}\n')
            flash('Se o email existe, você receberá um link para redefinir a senha.', 'success')
            return redirect(url_for('admin_login'))
        else:
            flash('Se o email existe, você receberá um link para redefinir a senha.', 'success')
            return redirect(url_for('admin_login'))
    return render_template('admin_forgot_password.html')

@app.route('/admin/reset-password/<token>', methods=['GET', 'POST'])
def admin_reset_password(token):
    admin = Admin.query.filter_by(reset_token=token).first()
    if not admin or admin.reset_token_expiry < datetime.utcnow():
        flash('Token inválido ou expirado.', 'error')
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
            flash('Senha redefinida com sucesso! Faça login com sua nova senha.', 'success')
            return redirect(url_for('admin_login'))
    return render_template('admin_reset_password.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_id', None)
    flash('Sessão encerrada.', 'success')
    return redirect(url_for('admin_login'))

@app.route('/admin/dashboard')
@admin_login_required
def admin_dashboard():
    teachers = Teacher.query.order_by(Teacher.id.desc()).all()
    return render_template('admin_dashboard.html', teachers=teachers)

@app.route('/admin/logs')
@admin_login_required
def admin_logs():
    logs = Log.query.order_by(Log.data.desc()).all()
    return render_template('admin_logs.html', logs=logs)

@app.route('/admin/administradores')
@admin_login_required
def admin_gerenciar():
    admins = Admin.query.order_by(Admin.data_criacao.desc()).all()
    admin_principal_email = 'admin@admin.com'
    return render_template('admin_gerenciar.html', admins=admins, admin_principal_email=admin_principal_email)

@app.route('/admin/novo-admin', methods=['GET', 'POST'])
@admin_login_required
def admin_novo():
    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        email = request.form.get('email', '').strip()
        senha = request.form.get('senha', '').strip()
        confirmacao = request.form.get('confirmacao', '').strip()
        
        erro = None
        if len(nome) < 3:
            erro = 'Nome deve ter pelo menos 3 caracteres.'
        elif not email or '@' not in email:
            erro = 'Email inválido.'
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
        registrar_log(f'Novo administrador criado: {email}', f'admin_id_{session.get("admin_id")}')
        flash('Administrador criado com sucesso!', 'success')
        return redirect(url_for('admin_gerenciar'))
    return render_template('admin_novo.html')

@app.route('/admin/remover-admin/<int:admin_id>', methods=['POST'])
@admin_login_required
def admin_remover(admin_id):
    admin = Admin.query.get_or_404(admin_id)
    if admin.email == 'admin@admin.com':
        flash('Não é possível remover o administrador principal.', 'error')
        return redirect(url_for('admin_gerenciar'))
    if admin.id == session.get('admin_id'):
        flash('Não é possível remover sua própria conta.', 'error')
        return redirect(url_for('admin_gerenciar'))
    
    email_removido = admin.email
    db.session.delete(admin)
    db.session.commit()
    registrar_log(f'Administrador removido: {email_removido}', f'admin_id_{session.get("admin_id")}')
    flash('Administrador removido com sucesso.', 'success')
    return redirect(url_for('admin_gerenciar'))

@app.route('/admin/remove/<int:teacher_id>', methods=['POST'])
@admin_login_required
def admin_remove_teacher(teacher_id):
    t = Teacher.query.get_or_404(teacher_id)
    nome_prof = t.nome
    db.session.delete(t)
    db.session.commit()
    registrar_log(f'Professor removido: {nome_prof}', f'admin_id_{session.get("admin_id")}')
    flash('Professor removido com sucesso.', 'success')
    return redirect(url_for('admin_dashboard'))

def create_admin_seed():
    # Cria admin padrão se não existir
    if not Admin.query.filter_by(email='admin@admin.com').first():
        admin = Admin(nome='Administrador', email='admin@admin.com', password_hash=generate_password_hash('admin123'))
        db.session.add(admin)
        db.session.commit()

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        create_admin_seed()
    app.run(host='0.0.0.0', port=5000, debug=True)
