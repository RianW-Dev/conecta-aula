import importlib.util as _importlib_util
import ipaddress
import logging
import os
import pkgutil as _pkgutil
import re
import secrets
import shutil
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps
from urllib.parse import urlsplit

from flask import Flask, abort, flash, redirect, render_template, request, send_from_directory, session, url_for
from flask_limiter import Limiter
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

if not hasattr(_pkgutil, "get_loader"):

    def _compat_get_loader(name):
        try:
            spec = _importlib_util.find_spec(name)
        except ValueError:
            return None
        return None if spec is None else getattr(spec, "loader", None)

    _pkgutil.get_loader = _compat_get_loader

basedir = os.path.abspath(os.path.dirname(__file__))
app = Flask(__name__, static_folder="static", template_folder="templates")
app.instance_path = basedir

# Configuração de produção
configured_database_url = os.environ.get("DATABASE_URL")
is_production = bool(
    os.environ.get("RENDER")
    or os.environ.get("RAILWAY")
    or os.environ.get("HEROKU")
    or (
        configured_database_url
        and not configured_database_url.startswith("sqlite")
    )
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

configured_secret_key = os.environ.get("SECRET_KEY")
if is_production and not configured_secret_key:
    raise RuntimeError("SECRET_KEY precisa estar configurada em ambientes de produção.")
app.secret_key = configured_secret_key or secrets.token_hex(32)
app.config["SECURITY_PASSWORD_HASH"] = "pbkdf2_sha256"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SECURE"] = bool(is_production)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=24)


db_path = os.environ.get("CONECTA_DB_PATH") or os.path.join(basedir, "teachers.db")
db_path = os.path.abspath(db_path)
database_url = os.environ.get("DATABASE_URL")
if database_url:
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)
    # Use psycopg3 for Python 3.13 compatibility
    database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
else:
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + db_path
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

csrf = CSRFProtect(app)


def get_client_ip():
    if is_production:
        forwarded_ip = request.headers.get("CF-Connecting-IP", "").strip()
        if forwarded_ip:
            try:
                return str(ipaddress.ip_address(forwarded_ip))
            except ValueError:
                logger.warning("Cabeçalho CF-Connecting-IP inválido; usando o endereço da conexão.")
    return request.remote_addr or "0.0.0.0"


app.config["RATELIMIT_STORAGE_URL"] = os.environ.get("RATELIMIT_STORAGE_URL")

limiter_storage = app.config.get("RATELIMIT_STORAGE_URL") or "memory://"
limiter = Limiter(
    app=app,
    key_func=get_client_ip,
    storage_uri=limiter_storage,
    default_limits=["1000 per day", "200 per hour"],
)


ALLOWED_EXTENSIONS = {"pdf"}
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg"}
LEGACY_UPLOAD_FOLDER = os.path.join(basedir, "static", "curriculos")
PRIVATE_UPLOAD_ROOT = os.path.abspath(os.environ.get("CONECTA_PRIVATE_UPLOAD_PATH") or os.path.join(app.instance_path, "private_uploads"))
UPLOAD_FOLDER = os.path.join(PRIVATE_UPLOAD_ROOT, "curriculos")
USER_PROFILE_PICS_FOLDER = os.path.join(basedir, "static", "profile_pics")
app.config["UPLOAD_ROOT"] = PRIVATE_UPLOAD_ROOT
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["USER_PROFILE_PICS_FOLDER"] = USER_PROFILE_PICS_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
MAX_FIELD_LENGTHS = {
    "nome": 60,
    "materias": 60,
    "cidade": 60,
    "descricao": 500,
    "email": 120,
    "contato": 120,
}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(USER_PROFILE_PICS_FOLDER, exist_ok=True)


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; object-src 'none'; frame-ancestors 'self'; base-uri 'self'; form-action 'self'",
    )
    if is_production:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


def allowed_file(filename, ext_set=ALLOWED_EXTENSIONS):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ext_set


def migrate_legacy_curricula():
    if not os.path.isdir(LEGACY_UPLOAD_FOLDER):
        return
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    for entry in os.scandir(LEGACY_UPLOAD_FOLDER):
        if not entry.is_file(follow_symlinks=False):
            continue
        destination = os.path.join(UPLOAD_FOLDER, entry.name)
        if os.path.exists(destination):
            os.remove(entry.path)
        else:
            shutil.move(entry.path, destination)
    try:
        os.rmdir(LEGACY_UPLOAD_FOLDER)
    except OSError:
        pass


def validate_file_mimetype(file_path):
    try:
        with open(file_path, "rb") as f:
            return f.read(5) == b"%PDF-"
    except OSError:
        return False




def save_private_curriculum(upload):
    if not upload or not upload.filename or not allowed_file(upload.filename):
        raise ValueError("Currículo deve ser um arquivo PDF válido.")

    filename = f"{secrets.token_hex(16)}.pdf"
    relative_path = f"curriculos/{filename}"
    destination = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    upload.save(destination)
    if not validate_file_mimetype(destination):
        try:
            os.remove(destination)
        except OSError:
            pass
        raise ValueError("Arquivo não é um PDF válido.")
    return relative_path


def remove_private_curriculum(relative_path):
    if not relative_path:
        return
    root = os.path.realpath(app.config["UPLOAD_ROOT"])
    candidate = os.path.realpath(os.path.join(root, relative_path))
    try:
        if os.path.commonpath([root, candidate]) != root or candidate == root:
            return
    except ValueError:
        return
    if os.path.isfile(candidate):
        os.remove(candidate)


def remove_profile_image(relative_path):
    if not relative_path or not relative_path.startswith("profile_pics/"):
        return
    root = os.path.realpath(app.config["USER_PROFILE_PICS_FOLDER"])
    candidate = os.path.realpath(os.path.join(basedir, "static", relative_path))
    try:
        if os.path.commonpath([root, candidate]) != root or candidate == root:
            return
    except ValueError:
        return
    if os.path.isfile(candidate):
        os.remove(candidate)


def detect_profile_image_format(file_path):
    try:
        with open(file_path, "rb") as image_file:
            header = image_file.read(12)
    except OSError:
        return None
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if header.startswith(b"\xff\xd8\xff"):
        return "jpg"
    return None


def normalize_input(value, _field_type="text"):
    if value is None:
        return value
    return str(value).strip()


def is_safe_redirect_target(target):
    if not isinstance(target, str) or not target.startswith("/"):
        return False
    if target.startswith("//") or target.startswith(chr(92)) or chr(92) in target:
        return False
    parsed = urlsplit(target)
    return not parsed.scheme and not parsed.netloc


def validate_field_length(field_name, field_value):
    if field_name in MAX_FIELD_LENGTHS:
        max_len = MAX_FIELD_LENGTHS[field_name]
        if len(field_value) > max_len:
            return f"{field_name} não pode ter mais de {max_len} caracteres."
    return None


login_manager = LoginManager(app)
login_manager.login_view = "login"


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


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
    aprovado = db.Column(db.Boolean, default=False, nullable=False)
    status_formacao = db.Column(db.String(50))
    detalhes_formacao = db.Column(db.String(200))


class Avaliacao(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    professor_id = db.Column(db.Integer, db.ForeignKey("teacher.id"), nullable=False)
    avaliador_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    nota = db.Column(db.Integer, nullable=False)
    comentario = db.Column(db.String(500))
    data = db.Column(db.DateTime, default=datetime.utcnow)
    professor = db.relationship("Teacher", backref=db.backref("avaliacoes", lazy=True))
    avaliador = db.relationship("User")
    __table_args__ = (
        db.UniqueConstraint(
            "professor_id", "avaliador_id",
            name="uq_avaliacao_professor_avaliador",
        ),
    )


class Log(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tipo = db.Column(db.String(50), nullable=False)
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


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(60), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    profile_pic = db.Column(db.String(255))
    bio = db.Column(db.Text)
    cidade = db.Column(db.String(60))
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def is_teacher(self):
        """Verifica se a conta possui um perfil profissional aprovado."""
        account = TeacherAccount.query.filter_by(user_id=self.id).first()
        if account:
            teacher = Teacher.query.get(account.teacher_id)
            return bool(teacher and teacher.aprovado)

        return False



class Mensagem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    tipo = db.Column(db.String(50))
    assunto = db.Column(db.String(200), nullable=False)
    mensagem = db.Column(db.Text, nullable=False)
    data = db.Column(db.DateTime, default=datetime.utcnow)
    lida = db.Column(db.Boolean, default=False)
    respondida = db.Column(db.Boolean, default=False)
    resposta = db.Column(db.Text)
    data_resposta = db.Column(db.DateTime)
    admin_id = db.Column(db.Integer, db.ForeignKey("admin.id"))


class Institution(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(30), nullable=False)
    city = db.Column(db.String(80), nullable=False)
    state = db.Column(db.String(2), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    is_verified = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Opportunity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(db.Integer, db.ForeignKey("institution.id"), nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False)
    subject = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text, nullable=False)
    city = db.Column(db.String(80), nullable=False)
    state = db.Column(db.String(2), nullable=False)
    modality = db.Column(db.String(20), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    remuneration = db.Column(db.Numeric(10, 2))
    status = db.Column(db.String(20), default="open", nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    institution = db.relationship("Institution", backref=db.backref("opportunities", lazy=True))


class TeacherAccount(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), unique=True, nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teacher.id"), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Application(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    opportunity_id = db.Column(db.Integer, db.ForeignKey("opportunity.id"), nullable=False, index=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teacher.id"), nullable=False, index=True)
    applicant_user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    cover_letter = db.Column(db.String(1000))
    status = db.Column(db.String(20), default="pending", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    opportunity = db.relationship("Opportunity", backref=db.backref("applications", lazy=True))
    teacher = db.relationship("Teacher")
    applicant = db.relationship("User")
    __table_args__ = (
        db.UniqueConstraint("opportunity_id", "teacher_id", name="uq_application_opportunity_teacher"),
    )


def registrar_log(tipo, mensagem, usuario="sistema", ip=None):
    if ip is None:
        ip = get_client_ip()
    log = Log(tipo=tipo, mensagem=mensagem, usuario=usuario, ip=ip)
    db.session.add(log)
    db.session.commit()


def build_contact_url(contato):
    if not contato:
        return "#"
    c = contato.strip()
    if c.startswith("http://") or c.startswith("https://"):
        return c
    digits = "".join(ch for ch in c if ch.isdigit())
    if len(digits) >= 8:
        return f"https://wa.me/{digits}"
    if c.startswith("@"):
        return f"https://t.me/{c[1:]}"
    return f"https://t.me/{c}"


def admin_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        try:
            admin_id = int(session.get("admin_id"))
        except (TypeError, ValueError):
            admin_id = None
        if not admin_id or not db.session.get(Admin, admin_id):
            session.pop("admin_id", None)
            session.pop("admin_email", None)
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)

    return decorated_function


def institution_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        institution = Institution.query.get(session.get("institution_id"))
        if not institution or not institution.is_active:
            session.pop("institution_id", None)
            flash("Entre na sua conta institucional para continuar.", "error")
            return redirect(url_for("institution_login"))
        return f(*args, **kwargs)

    return decorated_function


def get_teacher_account(user):
    return TeacherAccount.query.filter_by(user_id=user.id).first()


def get_current_institution():
    institution_id = session.get("institution_id")
    if not institution_id:
        return None
    institution = Institution.query.get(institution_id)
    return institution if institution and institution.is_active else None


def get_teacher_for_user(user):
    account = get_teacher_account(user)
    return Teacher.query.get(account.teacher_id) if account else None


def can_access_curriculum(teacher):
    try:
        admin_id = int(session.get("admin_id"))
    except (TypeError, ValueError):
        admin_id = None
    if admin_id and db.session.get(Admin, admin_id):
        return True

    if current_user.is_authenticated:
        own_teacher = get_teacher_for_user(current_user)
        if own_teacher and own_teacher.id == teacher.id:
            return True

    institution = get_current_institution()
    if institution:
        application = (
            Application.query.join(Opportunity)
            .filter(
                Application.teacher_id == teacher.id,
                Opportunity.institution_id == institution.id,
            )
            .first()
        )
        return application is not None
    return False


@app.route("/curriculos/<int:teacher_id>")
def download_curriculum(teacher_id):
    teacher = Teacher.query.get_or_404(teacher_id)
    if not teacher.curriculo or not can_access_curriculum(teacher):
        abort(404)
    return send_from_directory(
        app.config["UPLOAD_ROOT"],
        teacher.curriculo,
        as_attachment=True,
        download_name=f"curriculo-{teacher.id}.pdf",
    )


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/para-instituicoes")
def institution_solutions():
    return render_template("institution_landing.html")


@app.route("/sobre")
def sobre():
    return render_template("sobre.html")


@app.route("/como-funciona")
def como_funciona():
    return render_template("como_funciona.html")


@app.route("/termos")
def termos():
    return render_template("termos.html")


@app.route("/procurar-professores")
def procurar_professores():
    return redirect(url_for("teachers"))


@app.route("/privacidade")
def privacidade():
    return render_template("privacidade.html")


@app.route("/contato", methods=["GET", "POST"])
@limiter.limit("5 per minute; 30 per hour")
def contato():
    if request.method == "POST":
        nome = normalize_input(request.form.get("nome", "").strip())
        email = normalize_input(request.form.get("email", "").strip())
        tipo = normalize_input(request.form.get("tipo", "").strip())
        assunto = normalize_input(request.form.get("assunto", "").strip())
        mensagem = normalize_input(request.form.get("mensagem", "").strip())

        valid_email = bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email))
        invalid_fields = (
            not nome or len(nome) > 120
            or not valid_email or len(email) > 120
            or len(tipo) > 50
            or not assunto or len(assunto) > 200
            or not mensagem or len(mensagem) > 5000
        )
        if invalid_fields:
            flash(
                "Confira os campos: nome (até 120), e-mail válido, assunto (até 200) e mensagem (até 5.000 caracteres).",
                "error",
            )
        else:
            nova_mensagem = Mensagem(
                nome=nome, email=email, tipo=tipo, assunto=assunto, mensagem=mensagem
            )
            db.session.add(nova_mensagem)
            db.session.commit()
            registrar_log(
                "contato",
                f"Mensagem de {nome} ({email}): {assunto}",
                "público",
                get_client_ip(),
            )
            flash("Mensagem enviada com sucesso! Responderemos em breve.", "success")

    initial_type = normalize_input(request.args.get("tipo", "").strip())
    initial_subject = normalize_input(request.args.get("assunto", "").strip())
    return render_template(
        "contato.html",
        initial_type=initial_type,
        initial_subject=initial_subject,
    )


@app.route("/faq")
def faq():
    return render_template("faq.html")


@app.route("/signup", methods=["GET", "POST"])
@limiter.limit("3 per minute; 15 per hour")
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("profile"))
    if request.method == "POST":
        nome = normalize_input(request.form.get("nome", "").strip())
        email = normalize_input(request.form.get("email", "").strip())
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        erro = None
        if len(nome) < 3:
            erro = "Nome deve ter pelo menos 3 caracteres."
        elif len(password) < 12:
            erro = "Senha deve ter pelo menos 12 caracteres."
        elif password != confirm:
            erro = "Senhas não conferem."
        elif User.query.filter_by(email=email).first():
            erro = "Email já cadastrado."
        else:
            try:
                user = User(
                    nome=nome,
                    email=email,
                    password_hash=generate_password_hash(
                        password, method="pbkdf2:sha256"
                    ),
                )
                db.session.add(user)
                db.session.commit()
                registrar_log(
                    "user_criado", f"Novo usuário: {email}", "user", get_client_ip()
                )
                flash("Cadastro realizado com sucesso!", "success")
                session.clear()
                login_user(user)
                session.permanent = True
                return redirect(url_for("profile"))
            except Exception as e:
                db.session.rollback()
                erro = "Erro ao cadastrar usuário."
        if erro:
            flash(erro, "error")
    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute; 20 per hour")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("profile"))
    if request.method == "POST":
        email = normalize_input(request.form.get("email", "").strip())
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            next_p = request.args.get("next", "")
            session.clear()
            login_user(user)
            session.permanent = True
            registrar_log(
                "login_user", f"Usuário {user.id} logou", "user", get_client_ip()
            )
            if is_safe_redirect_target(next_p):
                return redirect(next_p)
            return redirect(url_for("profile"))
        else:
            flash("Email ou senha inválidos.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    registrar_log(
        "logout_user", f"Usuário {current_user.id} deslogou", "user", get_client_ip()
    )
    logout_user()
    return redirect(url_for("index"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    teacher = get_teacher_for_user(current_user)
    new_curriculum_path = None
    new_profile_path = None
    old_curriculum_path = teacher.curriculo if teacher else None
    old_profile_path = current_user.profile_pic

    if request.method == "POST":
        # Processar dados pessoais
        nome = normalize_input(request.form.get("nome", "").strip())
        bio = normalize_input(request.form.get("bio", "").strip(), "textarea")
        cidade = normalize_input(request.form.get("cidade", "").strip())
        
        erro = None
        if len(nome) < 3:
            erro = "Nome deve ter pelo menos 3 caracteres."
        
        if not erro:
            current_user.nome = nome
            current_user.bio = bio
            current_user.cidade = cidade
            
            # Processar foto de perfil apenas com assinaturas PNG/JPEG reconhecidas.
            if "profile_pic" in request.files:
                file = request.files["profile_pic"]
                if file and file.filename:
                    if not allowed_file(file.filename, ALLOWED_IMAGE_EXTENSIONS):
                        flash("Use uma imagem PNG ou JPEG.", "error")
                    else:
                        temp_name = f".upload-{secrets.token_hex(16)}"
                        temp_path = os.path.join(app.config["USER_PROFILE_PICS_FOLDER"], temp_name)
                        file.save(temp_path)
                        image_format = detect_profile_image_format(temp_path)
                        if not image_format:
                            os.remove(temp_path)
                            flash("O arquivo enviado não corresponde a uma imagem PNG ou JPEG válida.", "error")
                        else:
                            filename = f"{secrets.token_hex(16)}.{image_format}"
                            final_path = os.path.join(app.config["USER_PROFILE_PICS_FOLDER"], filename)
                            os.replace(temp_path, final_path)
                            new_profile_path = f"profile_pics/{filename}"
                            current_user.profile_pic = new_profile_path
            
            # Se for professor, processar dados de professor também
            if teacher:
                materias = normalize_input(request.form.get("materias", "").strip())
                modalidade = request.form.get("modalidade", "").strip()
                preco = normalize_input(request.form.get("preco", "").strip())
                disponibilidade = normalize_input(request.form.get("disponibilidade", "").strip())
                descricao = normalize_input(request.form.get("descricao", "").strip(), "textarea")
                contato = normalize_input(request.form.get("contato", "").strip())
                status_formacao = request.form.get("status_formacao", "").strip()
                detalhes_formacao = normalize_input(request.form.get("detalhes_formacao", "").strip())
                
                # Validações de professor
                if materias and len(materias) < 3:
                    erro = "Matérias deve ter pelo menos 3 caracteres."
                elif materias and not re.match(r"^[A-Za-zÀ-ÿ,\s]+$", materias):
                    erro = "Matérias deve conter apenas letras e vírgulas."
                elif contato:
                    contato_numeros = re.sub(r"\D", "", contato)
                    if len(contato_numeros) < 8:
                        erro = "Contato deve ser um número válido."
                
                if not erro:
                    teacher.materias = materias
                    teacher.cidade = cidade
                    teacher.modalidade = modalidade
                    teacher.preco = preco
                    teacher.disponibilidade = disponibilidade
                    teacher.descricao = descricao
                    teacher.contato = contato
                    teacher.status_formacao = status_formacao
                    teacher.detalhes_formacao = detalhes_formacao
                    
                    # Processar currículo se houver
                    if "curriculo" in request.files:
                        file = request.files["curriculo"]
                        if file and file.filename != "":
                            try:
                                new_curriculum_path = save_private_curriculum(file)
                                teacher.curriculo = new_curriculum_path
                            except ValueError as error:
                                flash(str(error), "error")
            
            if erro:
                db.session.rollback()
                remove_private_curriculum(new_curriculum_path)
                remove_profile_image(new_profile_path)
                flash(erro, "error")
            else:
                try:
                    db.session.commit()
                except Exception:
                    db.session.rollback()
                    remove_private_curriculum(new_curriculum_path)
                    remove_profile_image(new_profile_path)
                    flash("Não foi possível salvar as alterações. Tente novamente.", "error")
                else:
                    if new_curriculum_path and old_curriculum_path != new_curriculum_path:
                        remove_private_curriculum(old_curriculum_path)
                    if new_profile_path and old_profile_path != new_profile_path:
                        remove_profile_image(old_profile_path)
                    registrar_log(
                        "profile_updated",
                        f"Perfil atualizado: {current_user.id}",
                        "user",
                        get_client_ip(),
                    )
                    flash("Perfil atualizado com sucesso!", "success")
                    return redirect(url_for("profile"))
        else:
            flash(erro, "error")

    # Renderizar template apropriado
    if teacher and teacher.aprovado:
        # É professor aprovado - template completo
        num_disciplinas = 0
        if teacher.materias:
            disciplinas = [d.strip() for d in teacher.materias.split(",")]
            num_disciplinas = len(disciplinas)
        return render_template("profile.html", num_disciplinas=num_disciplinas, teacher=teacher)
    else:
        # É usuário comum
        return render_template("profile_user.html", teacher_profile=teacher)


@app.route("/professor-profile", methods=["GET", "POST"])
@login_required
def professor_profile_edit():
    teacher = get_teacher_for_user(current_user)
    if not teacher:
        flash("Você não possui um perfil de professor cadastrado.", "error")
        return redirect(url_for("profile"))

    new_curriculum_path = None
    old_curriculum_path = teacher.curriculo
    if request.method == "POST":
        # Coletar dados do formulário
        materias = normalize_input(request.form.get("materias", "").strip())
        cidade = normalize_input(request.form.get("cidade", "").strip())
        modalidade = request.form.get("modalidade", "").strip()
        preco = normalize_input(request.form.get("preco", "").strip())
        disponibilidade = normalize_input(
            request.form.get("disponibilidade", "").strip()
        )
        descricao = normalize_input(
            request.form.get("descricao", "").strip(), "textarea"
        )
        contato = normalize_input(request.form.get("contato", "").strip())
        status_formacao = request.form.get("status_formacao", "").strip()
        detalhes_formacao = normalize_input(
            request.form.get("detalhes_formacao", "").strip()
        )

        # Validações
        erro = None

        for field_name, field_value in [
            ("materias", materias),
            ("cidade", cidade),
            ("descricao", descricao),
        ]:
            if field_value:
                erro = validate_field_length(field_name, field_value)
                if erro:
                    break

        if not erro and len(materias) < 3:
            erro = "Matérias deve ter pelo menos 3 caracteres."
        elif not erro and not re.match(r"^[A-Za-zÀ-ÿ,\s]+$", materias):
            erro = "Matérias deve conter apenas letras e vírgulas."
        elif not erro and not cidade:
            erro = "Cidade é obrigatória."
        elif not erro and not disponibilidade:
            erro = "Disponibilidade é obrigatória."
        elif not erro and not contato:
            erro = "Contato é obrigatório."
        elif not erro and not status_formacao:
            erro = "Status de formação é obrigatório."
        else:
            if not erro:
                contato_numeros = re.sub(r"\D", "", contato)
                if len(contato_numeros) < 8:
                    erro = "Contato deve ser um número de WhatsApp ou Telegram válido."

        if erro:
            flash(erro, "error")
        else:
            # Atualizar dados do professor
            teacher.materias = materias
            teacher.cidade = cidade
            teacher.modalidade = modalidade
            teacher.preco = preco
            teacher.disponibilidade = disponibilidade
            teacher.descricao = descricao
            teacher.contato = contato
            teacher.status_formacao = status_formacao
            teacher.detalhes_formacao = detalhes_formacao

            # Processar upload de currículo se houver
            if "curriculo" in request.files:
                file = request.files["curriculo"]
                if file and file.filename != "":
                    try:
                        new_curriculum_path = save_private_curriculum(file)
                        teacher.curriculo = new_curriculum_path
                    except ValueError as error:
                        flash(str(error), "error")
                        registrar_log(
                            "invalid_pdf",
                            f"Tentativa de upload de arquivo inválido: {file.filename}",
                            f"user_{current_user.id}",
                            get_client_ip(),
                        )

            try:
                db.session.commit()
            except Exception:
                db.session.rollback()
                remove_private_curriculum(new_curriculum_path)
                flash("Não foi possível salvar as alterações. Tente novamente.", "error")
            else:
                if new_curriculum_path and old_curriculum_path != new_curriculum_path:
                    remove_private_curriculum(old_curriculum_path)
                registrar_log(
                    "professor_atualizado",
                    f"Professor {teacher.id} atualizou perfil",
                    f"user_{current_user.id}",
                    get_client_ip(),
                )
                flash("Perfil de professor atualizado com sucesso!", "success")
                return redirect(url_for("professor_profile_edit"))

    # Calcular estatísticas
    num_disciplinas = 0
    if teacher.materias:
        disciplinas = [d.strip() for d in teacher.materias.split(",")]
        num_disciplinas = len(disciplinas)

    return render_template(
        "professor_profile_edit.html", num_disciplinas=num_disciplinas, teacher=teacher
    )



@app.route("/register", methods=["GET", "POST"])
@limiter.limit("3 per minute; 10 per hour")
def register():
    if request.method == "POST":
        honeypot = request.form.get("website", "").strip()
        if honeypot:
            registrar_log(
                "spam_attempt",
                f"Honeypot acionado no registro: {honeypot}",
                ip=get_client_ip(),
            )
            flash("Solicitação inválida.", "error")
            return redirect(url_for("register"))

        # Coletar dados do formulário
        nome = normalize_input(request.form.get("nome", "").strip())
        email = normalize_input(request.form.get("email", "").strip())
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        materias = normalize_input(request.form.get("materias", "").strip())
        cidade = normalize_input(request.form.get("cidade", "").strip())
        modalidade = request.form.get("modalidade", "").strip()
        preco = normalize_input(request.form.get("preco", "").strip())
        disponibilidade = normalize_input(
            request.form.get("disponibilidade", "").strip()
        )
        descricao = normalize_input(
            request.form.get("descricao", "").strip(), "textarea"
        )
        contato = normalize_input(request.form.get("contato", "").strip())
        status_formacao = request.form.get("status_formacao", "").strip()
        detalhes_formacao = normalize_input(
            request.form.get("detalhes_formacao", "").strip()
        )

        erro = None

        # Validações de credenciais
        if not email or "@" not in email:
            erro = "Email é obrigatório e deve ser válido."
        elif User.query.filter_by(email=email).first():
            erro = "Este email já está cadastrado. Faça login ou use outro email."
        elif len(password) < 12:
            erro = "Senha deve ter pelo menos 12 caracteres."
        elif password != confirm_password:
            erro = "As senhas não conferem."
        
        # Validações de campos do professor
        if not erro:
            for field_name, field_value in [
                ("nome", nome),
                ("materias", materias),
                ("cidade", cidade),
                ("descricao", descricao),
            ]:
                if field_value:
                    erro = validate_field_length(field_name, field_value)
                    if erro:
                        break

        if not erro and len(nome) < 3:
            erro = "Nome deve ter pelo menos 3 caracteres."
        elif not erro and not materias or not re.match(r"^[A-Za-zÀ-ÿ,\s]+$", materias):
            erro = "Matérias é obrigatório e deve conter apenas letras e vírgulas."
        elif not erro and not cidade:
            erro = "Cidade é obrigatória."
        elif not erro and not disponibilidade:
            erro = "Disponibilidade é obrigatória."
        elif not erro and not contato:
            erro = "Contato é obrigatório."
        elif not erro and not status_formacao:
            erro = "Status de formação é obrigatório."
        else:
            if not erro:
                contato_numeros = re.sub(r"\D", "", contato)
                if len(contato_numeros) < 8:
                    erro = "Contato deve ser um número de WhatsApp ou Telegram válido."

        if erro:
            flash(erro, "error")
            return render_template(
                "register.html",
                nome=nome,
                email=email,
                materias=materias,
                cidade=cidade,
                modalidade=modalidade,
                preco=preco,
                disponibilidade=disponibilidade,
                descricao=descricao,
                contato=contato,
                status_formacao=status_formacao,
                detalhes_formacao=detalhes_formacao,
            )

        curriculo_path = None
        if "curriculo" in request.files:
            file = request.files["curriculo"]
            if file and file.filename != "":
                if not allowed_file(file.filename):
                    flash("Currículo deve ser um arquivo PDF válido.", "error")
                    return render_template(
                        "register.html",
                        nome=nome,
                        email=email,
                        materias=materias,
                        cidade=cidade,
                        modalidade=modalidade,
                        preco=preco,
                        disponibilidade=disponibilidade,
                        descricao=descricao,
                        contato=contato,
                        status_formacao=status_formacao,
                        detalhes_formacao=detalhes_formacao,
                    )

                try:
                    curriculo_path = save_private_curriculum(file)
                except ValueError as error:
                    flash(str(error), "error")
                    registrar_log(
                        "invalid_pdf",
                        f"Tentativa de upload de arquivo inválido: {file.filename}",
                        ip=get_client_ip(),
                    )
                    return render_template(
                        "register.html",
                        nome=nome,
                        email=email,
                        materias=materias,
                        cidade=cidade,
                        modalidade=modalidade,
                        preco=preco,
                        disponibilidade=disponibilidade,
                        descricao=descricao,
                        contato=contato,
                        status_formacao=status_formacao,
                        detalhes_formacao=detalhes_formacao,
                    )

        try:
            # Criar conta de usuário primeiro
            user = User(
                nome=nome,
                email=email,
                password_hash=generate_password_hash(
                    password, method="pbkdf2:sha256"
                ),
                cidade=cidade,
            )
            db.session.add(user)
            db.session.flush()  # Garante que o user.id está disponível

            # Criar perfil de professor
            teacher = Teacher(
                nome=nome,
                materias=materias,
                cidade=cidade,
                modalidade=modalidade,
                preco=preco,
                disponibilidade=disponibilidade,
                descricao=descricao,
                contato=contato,
                curriculo=curriculo_path,
                aprovado=False,
                status_formacao=status_formacao,
                detalhes_formacao=detalhes_formacao,
            )
            db.session.add(teacher)
            db.session.flush()
            db.session.add(TeacherAccount(user_id=user.id, teacher_id=teacher.id))
            db.session.commit()

            logger.info(f"✅ Usuário e Professor criados: {nome} (User ID: {user.id}, Teacher ID: {teacher.id})")
            registrar_log(
                "professor_criado", 
                f"Novo professor com conta: {nome} ({email})", 
                f"user_{user.id}", 
                get_client_ip()
            )

            # Fazer login automático com uma sessão nova
            session.clear()
            login_user(user)
            session.permanent = True

            flash(
                "Cadastro realizado com sucesso! Aguarde aprovação do administrador para que seu perfil fique visível.",
                "success",
            )
            return redirect(url_for("profile"))

        except Exception as e:
            db.session.rollback()
            remove_private_curriculum(curriculo_path)
            logger.error(f"Erro ao criar professor: {e}")
            flash("Erro ao realizar cadastro. Tente novamente.", "error")
            return render_template(
                "register.html",
                nome=nome,
                email=email,
                materias=materias,
                cidade=cidade,
                modalidade=modalidade,
                preco=preco,
                disponibilidade=disponibilidade,
                descricao=descricao,
                contato=contato,
                status_formacao=status_formacao,
                detalhes_formacao=detalhes_formacao,
            )

    return render_template("register.html")



@app.route("/teachers", methods=["GET"])
@login_required
def teachers():
    materia = normalize_input(request.args.get("materia", "").strip())
    cidade = normalize_input(request.args.get("cidade", "").strip())
    modalidade = request.args.get("modalidade", "").strip()
    disp = normalize_input(request.args.get("disponibilidade", "").strip())

    # Só buscar professores se houver pelo menos um filtro aplicado
    results = []
    has_filters = materia or cidade or modalidade or disp
    
    if has_filters:
        query = Teacher.query.filter_by(aprovado=True)
        if materia:
            query = query.filter(Teacher.materias.ilike(f"%{materia}%"))
        if cidade:
            query = query.filter(Teacher.cidade.ilike(f"%{cidade}%"))
        if modalidade:
            query = query.filter(Teacher.modalidade.ilike(f"%{modalidade}%"))
        if disp:
            query = query.filter(Teacher.disponibilidade.ilike(f"%{disp}%"))

        # Buscar professores com suas avaliações
        teachers = query.all()

        # Calcular média de avaliações para cada professor
        teachers_with_ratings = []
        for teacher in teachers:
            avaliacoes = Avaliacao.query.filter_by(professor_id=teacher.id).all()
            if avaliacoes:
                media = sum(av.nota for av in avaliacoes) / len(avaliacoes)
            else:
                media = 0
            teachers_with_ratings.append((teacher, media))

        # Ordenar por média (melhores primeiro), depois por ID
        teachers_with_ratings.sort(key=lambda x: (x[1], x[0].id), reverse=True)
        results = [teacher for teacher, rating in teachers_with_ratings]

    return render_template(
        "teachers.html",
        teachers=results,
        has_filters=has_filters,
        filters={
            "materia": materia,
            "cidade": cidade,
            "modalidade": modalidade,
            "disponibilidade": disp,
        },
    )


@app.route("/professor/<int:prof_id>", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per day", methods=["POST"])
def professor_profile(prof_id):
    prof = Teacher.query.filter_by(id=prof_id, aprovado=True).first_or_404()
    contact_url = build_contact_url(prof.contato)

    if request.method == "POST":
        nota = request.form.get("nota")
        comentario = normalize_input(
            request.form.get("comentario", "").strip(), "textarea"
        )
        own_teacher = get_teacher_for_user(current_user)

        erro = None
        try:
            nota_int = int(nota)
            if nota_int < 1 or nota_int > 5:
                erro = "Nota deve ser de 1 a 5."
        except (TypeError, ValueError):
            erro = "Nota inválida."

        if not erro and own_teacher and own_teacher.id == prof.id:
            erro = "Você não pode avaliar o seu próprio perfil."
        elif not erro and Avaliacao.query.filter_by(
            professor_id=prof.id, avaliador_id=current_user.id
        ).first():
            erro = "Você já avaliou este professor."
        elif not erro and comentario and len(comentario) > 500:
            erro = "Comentário não pode ter mais de 500 caracteres."

        if erro:
            flash(erro, "error")
        else:
            avaliacao = Avaliacao(
                professor_id=prof.id,
                avaliador_id=current_user.id,
                nota=nota_int,
                comentario=comentario,
            )
            db.session.add(avaliacao)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("Você já avaliou este professor.", "info")
            else:
                registrar_log(
                    "avaliacao_criada",
                    f"Professor {prof.id} avaliado com nota {nota_int}",
                    f"user_{current_user.id}",
                    get_client_ip(),
                )
                flash("Avaliação registrada com sucesso!", "success")

        return redirect(url_for("professor_profile", prof_id=prof.id))

    avals = (
        Avaliacao.query.filter_by(professor_id=prof.id)
        .order_by(Avaliacao.data.desc())
        .all()
    )
    media = None
    if avals:
        media = round(sum(a.nota for a in avals) / len(avals), 2)

    return render_template(
        "professor.html",
        professor=prof,
        contact_url=contact_url,
        avaliacoes=avals,
        media=media,
    )


@app.route("/admin/login", methods=["GET", "POST"])
@limiter.limit("5 per minute; 20 per hour")
def admin_login():
    if session.get("admin_id"):
        try:
            existing_admin = db.session.get(Admin, int(session.get("admin_id")))
        except (TypeError, ValueError):
            existing_admin = None
        if existing_admin:
            return redirect(url_for("admin_dashboard"))
        session.clear()

    if request.method == "POST":
        email = normalize_input(request.form.get("email", "").strip())
        password = request.form.get("password", "")
        ip = get_client_ip()

        admin = Admin.query.filter_by(email=email).first()

        if admin and check_password_hash(admin.password_hash, password):
            session.clear()
            session.permanent = True
            session["admin_id"] = admin.id
            session["admin_email"] = admin.email
            registrar_log(
                "login_sucesso", f"Admin login bem-sucedido", f"admin_{admin.id}", ip
            )
            flash("Login realizado com sucesso!", "success")
            return redirect(url_for("admin_dashboard"))
        else:
            registrar_log(
                "login_falha",
                f"Tentativa de login com email: {email}",
                "não autenticado",
                ip,
            )
            flash("Email ou senha inválidos.", "error")

    return render_template("admin_login.html")


@app.route("/admin/forgot-password")
def admin_forgot_password():
    return render_template("admin_forgot_password.html")


@app.route("/admin/reset-password/<token>", methods=["GET", "POST"])
@limiter.limit("5 per minute; 10 per hour")
def admin_reset_password(token):
    flash("A redefinição automática de senha ainda não está disponível.", "error")
    return redirect(url_for("admin_login"))


@app.route("/admin/logout", methods=["POST"])
@admin_login_required
def admin_logout():
    admin_id = session.get("admin_id")
    session.clear()
    registrar_log("logout", f"Admin logout", f"admin_{admin_id}", get_client_ip())
    flash("Sessão encerrada.", "success")
    return redirect(url_for("admin_login"))


@app.route("/admin/dashboard", methods=["GET"])
@admin_login_required
def admin_dashboard():
    teachers = Teacher.query.order_by(Teacher.id.desc()).all()
    linked_teacher_ids = {
        account.teacher_id for account in TeacherAccount.query.with_entities(TeacherAccount.teacher_id).all()
    }
    pending_institutions = Institution.query.filter_by(is_verified=False).count()
    stats = {
        "teachers_total": Teacher.query.count(),
        "teachers_approved": Teacher.query.filter_by(aprovado=True).count(),
        "teachers_pending": Teacher.query.filter_by(aprovado=False).count(),
        "institutions_total": Institution.query.count(),
        "institutions_verified": Institution.query.filter_by(is_verified=True).count(),
        "institutions_pending": pending_institutions,
        "institutions_inactive": Institution.query.filter_by(is_active=False).count(),
        "opportunities_total": Opportunity.query.count(),
        "opportunities_open": Opportunity.query.filter_by(status="open").count(),
        "opportunities_filled": Opportunity.query.filter_by(status="filled").count(),
        "opportunities_closed": Opportunity.query.filter_by(status="closed").count(),
        "applications_total": Application.query.count(),
        "applications_pending": Application.query.filter_by(status="pending").count(),
        "applications_selected": Application.query.filter_by(status="selected").count(),
        "applications_not_selected": Application.query.filter(
            Application.status.in_(["rejected", "not_selected"])
        ).count(),
        "commercial_leads_new": Mensagem.query.filter_by(
            tipo="interesse_comercial", lida=False
        ).count(),
    }
    recent_institutions = Institution.query.order_by(
        Institution.created_at.desc()
    ).limit(6).all()
    recent_opportunities = Opportunity.query.order_by(
        Opportunity.created_at.desc()
    ).limit(6).all()
    return render_template(
        "admin_dashboard.html",
        teachers=teachers,
        linked_teacher_ids=linked_teacher_ids,
        pending_institutions=pending_institutions,
        stats=stats,
        recent_institutions=recent_institutions,
        recent_opportunities=recent_opportunities,
    )


@app.route("/admin/instituicoes")
@admin_login_required
def admin_institutions():
    institutions = Institution.query.order_by(
        Institution.is_active.desc(),
        Institution.is_verified.asc(),
        Institution.created_at.desc(),
    ).all()
    return render_template("admin_institutions.html", institutions=institutions)


@app.route("/admin/instituicoes/<int:institution_id>/verificar", methods=["POST"])
@admin_login_required
def admin_verify_institution(institution_id):
    institution = Institution.query.get_or_404(institution_id)
    institution.is_verified = True
    db.session.commit()
    registrar_log(
        "instituicao_verificada",
        f"Instituição verificada: {institution.name} ({institution.email})",
        f"admin_{session.get('admin_id')}",
        get_client_ip(),
    )
    flash("Instituição verificada. Suas oportunidades agora podem aparecer publicamente.", "success")
    return redirect(url_for("admin_institutions"))


@app.route("/admin/instituicoes/<int:institution_id>/revogar", methods=["POST"])
@admin_login_required
def admin_revoke_institution(institution_id):
    institution = Institution.query.get_or_404(institution_id)
    institution.is_verified = False
    db.session.commit()
    registrar_log(
        "instituicao_verificacao_revogada",
        f"Verificação revogada: {institution.name} ({institution.email})",
        f"admin_{session.get('admin_id')}",
        get_client_ip(),
    )
    flash("Verificação institucional revogada.", "success")
    return redirect(url_for("admin_institutions"))


@app.route("/admin/instituicoes/<int:institution_id>/status", methods=["POST"])
@admin_login_required
def admin_update_institution_status(institution_id):
    institution = Institution.query.get_or_404(institution_id)
    requested_status = request.form.get("status", "").strip()
    if requested_status not in {"active", "inactive"}:
        flash("Status institucional inválido.", "error")
        return redirect(url_for("admin_institutions"))

    institution.is_active = requested_status == "active"
    db.session.commit()
    action = "reativada" if institution.is_active else "desativada"
    registrar_log(
        "instituicao_status_atualizado",
        f"Instituição {action}: {institution.name} ({institution.email})",
        f"admin_{session.get('admin_id')}",
        get_client_ip(),
    )
    flash(
        f"Instituição {action} com sucesso.",
        "success",
    )
    return redirect(url_for("admin_institutions"))


@app.route("/admin/logs", methods=["GET"])
@admin_login_required
def admin_logs():
    logs = Log.query.order_by(Log.data.desc()).all()
    return render_template("admin_logs.html", logs=logs)


@app.route("/admin/mensagens", methods=["GET"])
@admin_login_required
def admin_mensagens():
    page = request.args.get("page", 1, type=int)
    per_page = 20

    # Filtros
    status = request.args.get("status", "todas")
    tipo = request.args.get("tipo", "todos")

    query = Mensagem.query

    if status == "nao_lidas":
        query = query.filter_by(lida=False)
    elif status == "lidas":
        query = query.filter_by(lida=True)
    elif status == "respondidas":
        query = query.filter_by(respondida=True)
    elif status == "nao_respondidas":
        query = query.filter_by(respondida=False)

    if tipo != "todos":
        query = query.filter_by(tipo=tipo)

    mensagens = query.order_by(Mensagem.data.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    # Estatísticas
    total = Mensagem.query.count()
    nao_lidas = Mensagem.query.filter_by(lida=False).count()
    nao_respondidas = Mensagem.query.filter_by(respondida=False).count()

    stats = {"total": total, "nao_lidas": nao_lidas, "nao_respondidas": nao_respondidas}

    return render_template(
        "admin_mensagens.html",
        mensagens=mensagens,
        stats=stats,
        status_atual=status,
        tipo_atual=tipo,
    )


@app.route("/admin/mensagem/<int:mensagem_id>", methods=["GET", "POST"])
@admin_login_required
def admin_mensagem_detalhes(mensagem_id):
    mensagem = Mensagem.query.get_or_404(mensagem_id)

    if request.method == "POST":
        resposta = normalize_input(request.form.get("resposta", "").strip())

        if resposta:
            mensagem.resposta = resposta
            mensagem.respondida = True
            mensagem.data_resposta = datetime.utcnow()
            mensagem.admin_id = session.get("admin_id")
            db.session.commit()

            registrar_log(
                "mensagem_respondida",
                f"Resposta enviada para mensagem #{mensagem.id}",
                f"admin_{session.get('admin_id')}",
                get_client_ip(),
            )

            flash("Resposta salva com sucesso!", "success")
            return redirect(url_for("admin_mensagem_detalhes", mensagem_id=mensagem_id))
        else:
            flash("Por favor, digite uma resposta.", "error")

    return render_template("admin_mensagem_detalhes.html", mensagem=mensagem)


@app.route("/admin/mensagem/<int:mensagem_id>/marcar-lida", methods=["POST"])
@admin_login_required
def admin_marcar_lida(mensagem_id):
    mensagem = Mensagem.query.get_or_404(mensagem_id)
    mensagem.lida = not mensagem.lida
    db.session.commit()

    status = "lida" if mensagem.lida else "não lida"
    registrar_log(
        "mensagem_status",
        f"Mensagem #{mensagem.id} marcada como {status}",
        f"admin_{session.get('admin_id')}",
        get_client_ip(),
    )

    flash(f"Mensagem marcada como {status}.", "success")
    return redirect(url_for("admin_mensagens"))


@app.route("/admin/mensagem/<int:mensagem_id>/excluir", methods=["POST"])
@admin_login_required
def admin_excluir_mensagem(mensagem_id):
    mensagem = Mensagem.query.get_or_404(mensagem_id)

    # Registrar exclusão antes de excluir
    registrar_log(
        "mensagem_excluida",
        f"Mensagem excluída: {mensagem.nome} ({mensagem.email}) - {mensagem.assunto}",
        f"admin_{session.get('admin_id')}",
        get_client_ip(),
    )

    db.session.delete(mensagem)
    db.session.commit()

    flash("Mensagem excluída com sucesso.", "success")
    return redirect(url_for("admin_mensagens"))


@app.route("/admin/administradores", methods=["GET"])
@admin_login_required
def admin_gerenciar():
    admins = Admin.query.order_by(Admin.data_criacao.desc()).all()
    return render_template(
        "admin_gerenciar.html",
        admins=admins,
        current_admin_id=int(session["admin_id"]),
    )


@app.route("/admin/novo-admin", methods=["GET", "POST"])
@admin_login_required
def admin_novo():
    if request.method == "POST":
        nome = normalize_input(request.form.get("nome", "").strip())
        email = normalize_input(request.form.get("email", "").strip())
        senha = request.form.get("senha", "").strip()
        confirmacao = request.form.get("confirmacao", "").strip()

        erro = None

        if len(nome) < 3:
            erro = "Nome deve ter pelo menos 3 caracteres."
        elif validate_field_length("nome", nome):
            erro = validate_field_length("nome", nome)
        elif not email or "@" not in email:
            erro = "Email inválido."
        elif validate_field_length("email", email):
            erro = validate_field_length("email", email)
        elif Admin.query.filter_by(email=email).first():
            erro = "Email já cadastrado."
        elif len(senha) < 12:
            erro = "Senha deve ter no mínimo 12 caracteres."
        elif senha != confirmacao:
            erro = "Senhas não conferem."

        if erro:
            flash(erro, "error")
            return render_template("admin_novo.html", nome=nome, email=email)

        admin = Admin(
            nome=nome,
            email=email,
            password_hash=generate_password_hash(senha, method="pbkdf2:sha256"),
        )
        db.session.add(admin)
        db.session.commit()
        registrar_log(
            "admin_criado",
            f"Novo admin: {email}",
            f"admin_{session.get('admin_id')}",
            get_client_ip(),
        )
        flash("Administrador criado com sucesso!", "success")
        return redirect(url_for("admin_gerenciar"))

    return render_template("admin_novo.html")


@app.route("/admin/remover-admin/<int:admin_id>", methods=["POST"])
@admin_login_required
def admin_remover(admin_id):
    admin = Admin.query.get_or_404(admin_id)

    if Admin.query.count() <= 1:
        flash("Não é possível remover o último administrador.", "error")
        registrar_log(
            "remocao_ultimo_admin_bloqueada",
            "Tentativa de remover o último administrador",
            f"admin_{session.get('admin_id')}",
            get_client_ip(),
        )
        return redirect(url_for("admin_gerenciar"))

    if admin.id == session.get("admin_id"):
        flash("Não é possível remover sua própria conta.", "error")
        registrar_log(
            "autoremocao_bloqueada",
            f"Admin tentou remover sua própria conta",
            f"admin_{session.get('admin_id')}",
            get_client_ip(),
        )
        return redirect(url_for("admin_gerenciar"))

    email_removido = admin.email
    db.session.delete(admin)
    db.session.commit()
    registrar_log(
        "admin_removido",
        f"Admin removido: {email_removido}",
        f"admin_{session.get('admin_id')}",
        get_client_ip(),
    )
    flash("Administrador removido com sucesso.", "success")
    return redirect(url_for("admin_gerenciar"))


@app.route("/admin/remove/<int:teacher_id>", methods=["POST"])
@admin_login_required
def admin_remove_teacher(teacher_id):
    t = Teacher.query.get_or_404(teacher_id)
    nome_prof = t.nome

    Application.query.filter_by(teacher_id=teacher_id).delete(synchronize_session=False)
    TeacherAccount.query.filter_by(teacher_id=teacher_id).delete(synchronize_session=False)
    Avaliacao.query.filter_by(professor_id=teacher_id).delete(synchronize_session=False)

    if t.curriculo:
        pdf_path = os.path.join(app.config["UPLOAD_ROOT"], t.curriculo)
        if os.path.exists(pdf_path):
            os.remove(pdf_path)

    db.session.delete(t)
    db.session.commit()
    registrar_log(
        "professor_removido",
        f"Professor removido: {nome_prof}",
        f"admin_{session.get('admin_id')}",
        get_client_ip(),
    )
    flash("Professor removido com sucesso.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/aprovar/<int:teacher_id>", methods=["POST"])
@admin_login_required
def admin_aprovar_teacher(teacher_id):
    t = Teacher.query.get_or_404(teacher_id)
    t.aprovado = True
    db.session.commit()
    registrar_log(
        "professor_aprovado",
        f"Professor aprovado: {t.nome}",
        f"admin_{session.get('admin_id')}",
        get_client_ip(),
    )
    flash("Professor aprovado com sucesso!", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/rejeitar/<int:teacher_id>", methods=["POST"])
@admin_login_required
def admin_rejeitar_teacher(teacher_id):
    t = Teacher.query.get_or_404(teacher_id)
    nome_prof = t.nome

    Application.query.filter_by(teacher_id=teacher_id).delete(synchronize_session=False)
    TeacherAccount.query.filter_by(teacher_id=teacher_id).delete(synchronize_session=False)
    Avaliacao.query.filter_by(professor_id=teacher_id).delete(synchronize_session=False)

    if t.curriculo:
        pdf_path = os.path.join(app.config["UPLOAD_ROOT"], t.curriculo)
        if os.path.exists(pdf_path):
            os.remove(pdf_path)

    db.session.delete(t)
    db.session.commit()
    registrar_log(
        "professor_rejeitado",
        f"Professor rejeitado: {nome_prof}",
        f"admin_{session.get('admin_id')}",
        get_client_ip(),
    )
    flash("Professor rejeitado e removido.", "success")
    return redirect(url_for("admin_dashboard"))




# Rota admin: Criar conta para professor existente
@app.route("/admin/criar-conta-professor/<int:teacher_id>", methods=["GET", "POST"])
@admin_login_required
def admin_criar_conta_professor(teacher_id):
    teacher = Teacher.query.get_or_404(teacher_id)
    teacher_account = TeacherAccount.query.filter_by(teacher_id=teacher.id).first()
    if teacher_account:
        flash("Este perfil profissional já está vinculado a uma conta.", "error")
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":
        mode = request.form.get("mode", "create").strip()
        email = normalize_input(request.form.get("email", "").strip().lower())
        error = None

        if not email or "@" not in email or len(email) > 120:
            error = "Informe um e-mail válido."
        elif mode == "link":
            user = User.query.filter_by(email=email).first()
            if not user:
                error = "Não encontramos uma conta com esse e-mail."
            elif request.form.get("confirm_identity") != "yes":
                error = "Confirme que o professor controla o e-mail informado antes de vincular a conta."
            elif TeacherAccount.query.filter_by(user_id=user.id).first():
                error = "Essa conta já está vinculada a outro perfil profissional."
            else:
                try:
                    db.session.add(TeacherAccount(user_id=user.id, teacher_id=teacher.id))
                    db.session.commit()
                    registrar_log(
                        "admin_vinculou_professor",
                        f"Perfil profissional {teacher.id} vinculado à conta {user.id} após confirmação manual",
                        f"admin_{session.get('admin_id')}",
                        get_client_ip(),
                    )
                    flash("Conta existente vinculada ao perfil profissional.", "success")
                    return redirect(url_for("admin_dashboard"))
                except Exception:
                    db.session.rollback()
                    flash("Não foi possível concluir o vínculo. Confira se o perfil já está associado.", "error")
        elif mode == "create":
            if User.query.filter_by(email=email).first():
                error = "Este e-mail já está em uso. Para uma conta existente, use a opção de vínculo manual."
            elif User.query.filter_by(nome=teacher.nome).first():
                error = "Já existe uma conta com este nome. Para evitar associação incorreta, confira o e-mail e use o vínculo manual."
            else:
                password = request.form.get("password", "")
                confirm_password = request.form.get("confirm_password", "")
                if len(password) < 12:
                    error = "A senha deve ter pelo menos 12 caracteres."
                elif password != confirm_password:
                    error = "As senhas não conferem."
                else:
                    try:
                        user = User(
                            nome=teacher.nome,
                            email=email,
                            password_hash=generate_password_hash(password, method="pbkdf2:sha256"),
                            cidade=teacher.cidade,
                        )
                        db.session.add(user)
                        db.session.flush()
                        db.session.add(TeacherAccount(user_id=user.id, teacher_id=teacher.id))
                        db.session.commit()
                        registrar_log(
                            "admin_criou_conta_professor",
                            f"Conta criada e vinculada ao perfil profissional {teacher.id}",
                            f"admin_{session.get('admin_id')}",
                            get_client_ip(),
                        )
                        flash(f"Conta criada com sucesso para {teacher.nome}.", "success")
                        return redirect(url_for("admin_dashboard"))
                    except Exception:
                        db.session.rollback()
                        error = "Erro ao criar a conta. Tente novamente."
        else:
            error = "Selecione uma operação válida."

        if error:
            flash(error, "error")

    return render_template("admin_criar_conta_professor.html", teacher=teacher)


@app.route("/instituicoes/cadastro", methods=["GET", "POST"])
@limiter.limit("3 per minute; 15 per hour")
def institution_register():
    if request.method == "POST":
        name = normalize_input(request.form.get("name", "").strip())
        email = normalize_input(request.form.get("email", "").strip().lower())
        phone = normalize_input(request.form.get("phone", "").strip())
        city = normalize_input(request.form.get("city", "").strip())
        state = normalize_input(request.form.get("state", "").strip().upper())
        password = request.form.get("password", "")
        confirmation = request.form.get("confirmation", "")

        error = None
        if len(name) < 3 or len(name) > 120:
            error = "O nome da instituição deve ter entre 3 e 120 caracteres."
        elif "@" not in email or len(email) > 120:
            error = "Informe um email válido."
        elif Institution.query.filter_by(email=email).first():
            error = "Este email já possui uma conta institucional."
        elif len(phone) < 8 or len(phone) > 30:
            error = "Informe um telefone válido com DDD."
        elif not city or len(city) > 80:
            error = "Informe a cidade da instituição."
        elif not re.fullmatch(r"[A-Z]{2}", state):
            error = "Informe uma sigla de estado válida com duas letras."
        elif len(password) < 12:
            error = "A senha deve ter pelo menos 12 caracteres."
        elif password != confirmation:
            error = "As senhas não conferem."

        if error:
            flash(error, "error")
            return render_template(
                "institution_register.html",
                name=name, email=email, phone=phone, city=city, state=state,
            )

        institution = Institution(
            name=name,
            email=email,
            phone=phone,
            city=city,
            state=state,
            password_hash=generate_password_hash(password, method="pbkdf2:sha256"),
        )
        db.session.add(institution)
        db.session.commit()
        session.clear()
        session["institution_id"] = institution.id
        session.permanent = True
        flash("Conta institucional criada. Complete seu primeiro cadastro de oportunidade.", "success")
        return redirect(url_for("institution_dashboard"))

    return render_template("institution_register.html")


@app.route("/instituicoes/login", methods=["GET", "POST"])
@limiter.limit("5 per minute; 20 per hour")
def institution_login():
    if request.method == "POST":
        email = normalize_input(request.form.get("email", "").strip().lower())
        password = request.form.get("password", "")
        institution = Institution.query.filter_by(email=email, is_active=True).first()
        if institution and check_password_hash(institution.password_hash, password):
            session.clear()
            session["institution_id"] = institution.id
            session.permanent = True
            return redirect(url_for("institution_dashboard"))
        flash("Email ou senha inválidos.", "error")
    return render_template("institution_login.html")


@app.route("/instituicoes/logout", methods=["POST"])
@institution_login_required
def institution_logout():
    session.pop("institution_id", None)
    flash("Sessão institucional encerrada.", "success")
    return redirect(url_for("institution_login"))


@app.route("/instituicoes/painel")
@institution_login_required
def institution_dashboard():
    institution = get_current_institution()
    opportunities = (
        Opportunity.query.filter_by(institution_id=institution.id)
        .order_by(Opportunity.created_at.desc())
        .all()
    )
    total_applications = (
        Application.query.join(Opportunity)
        .filter(Opportunity.institution_id == institution.id)
        .count()
    )
    open_count = sum(1 for item in opportunities if item.status == "open")
    return render_template(
        "institution_dashboard.html",
        institution=institution,
        opportunities=opportunities,
        total_applications=total_applications,
        open_count=open_count,
    )


@app.route("/instituicoes/oportunidades/nova", methods=["GET", "POST"])
@institution_login_required
def institution_new_opportunity():
    institution = get_current_institution()
    if request.method == "POST":
        title = normalize_input(request.form.get("title", "").strip())
        subject = normalize_input(request.form.get("subject", "").strip())
        description = normalize_input(request.form.get("description", "").strip(), "textarea")
        city = normalize_input(request.form.get("city", "").strip())
        state = normalize_input(request.form.get("state", "").strip().upper())
        modality = request.form.get("modality", "").strip()
        date_raw = request.form.get("start_date", "").strip()
        start_raw = request.form.get("start_time", "").strip()
        end_raw = request.form.get("end_time", "").strip()
        remuneration_raw = request.form.get("remuneration", "").strip()

        error = None
        start_date = start_time = end_time = None
        remuneration = None
        try:
            start_date = datetime.strptime(date_raw, "%Y-%m-%d").date()
            start_time = datetime.strptime(start_raw, "%H:%M").time()
            end_time = datetime.strptime(end_raw, "%H:%M").time()
        except ValueError:
            error = "Informe uma data e horários válidos."

        if not error and start_date < datetime.utcnow().date():
            error = "A data da oportunidade não pode estar no passado."
        elif not error and end_time <= start_time:
            error = "O horário final precisa ser posterior ao horário inicial."
        elif not error and (not title or len(title) > 120):
            error = "Informe um título com até 120 caracteres."
        elif not error and (not subject or len(subject) > 80):
            error = "Informe a disciplina."
        elif not error and (not description or len(description) > 3000):
            error = "A descrição é obrigatória e deve ter até 3.000 caracteres."
        elif not error and (not city or len(city) > 80):
            error = "Informe a cidade."
        elif not error and not re.fullmatch(r"[A-Z]{2}", state):
            error = "Informe a sigla do estado."
        elif not error and modality not in {"presencial", "online", "hibrido"}:
            error = "Selecione uma modalidade válida."

        if not error and remuneration_raw:
            try:
                remuneration = Decimal(remuneration_raw.replace(",", "."))
                if remuneration < 0 or remuneration > Decimal("99999999.99"):
                    raise InvalidOperation
            except (InvalidOperation, ValueError):
                error = "Informe uma remuneração válida."

        if error:
            flash(error, "error")
            return render_template(
                "institution_opportunity_form.html",
                institution=institution,
                form=request.form,
            )

        opportunity = Opportunity(
            institution_id=institution.id,
            title=title,
            subject=subject,
            description=description,
            city=city,
            state=state,
            modality=modality,
            start_date=start_date,
            start_time=start_time,
            end_time=end_time,
            remuneration=remuneration,
        )
        db.session.add(opportunity)
        db.session.commit()
        flash("Oportunidade publicada com sucesso.", "success")
        return redirect(url_for("institution_dashboard"))

    return render_template(
        "institution_opportunity_form.html",
        institution=institution,
        form={},
    )


@app.route("/instituicoes/oportunidades/<int:opportunity_id>/candidaturas")
@institution_login_required
def institution_applications(opportunity_id):
    institution = get_current_institution()
    opportunity = Opportunity.query.filter_by(
        id=opportunity_id, institution_id=institution.id
    ).first_or_404()
    applications = (
        Application.query.filter_by(opportunity_id=opportunity.id)
        .order_by(Application.created_at.asc())
        .all()
    )
    return render_template(
        "institution_applications.html",
        institution=institution,
        opportunity=opportunity,
        applications=applications,
    )


@app.route("/instituicoes/candidaturas/<int:application_id>/status", methods=["POST"])
@institution_login_required
def institution_update_application(application_id):
    institution = get_current_institution()
    application = Application.query.join(Opportunity).filter(
        Application.id == application_id,
        Opportunity.institution_id == institution.id,
    ).first_or_404()
    new_status = request.form.get("status", "").strip()
    if new_status not in {"selected", "rejected"}:
        flash("Status de candidatura inválido.", "error")
        return redirect(url_for("institution_applications", opportunity_id=application.opportunity_id))
    if application.opportunity.status != "open" or application.status != "pending":
        flash("Esta candidatura não está mais disponível para alteração.", "error")
        return redirect(url_for("institution_applications", opportunity_id=application.opportunity_id))

    if new_status == "selected":
        application.status = "selected"
        application.opportunity.status = "filled"
        for other in Application.query.filter_by(
            opportunity_id=application.opportunity_id
        ).all():
            if other.id != application.id and other.status == "pending":
                other.status = "not_selected"
    else:
        application.status = "rejected"

    db.session.commit()
    flash("Candidatura atualizada.", "success")
    return redirect(url_for("institution_applications", opportunity_id=application.opportunity_id))


@app.route("/instituicoes/oportunidades/<int:opportunity_id>/encerrar", methods=["POST"])
@institution_login_required
def institution_close_opportunity(opportunity_id):
    institution = get_current_institution()
    opportunity = Opportunity.query.filter_by(
        id=opportunity_id, institution_id=institution.id
    ).first_or_404()
    if opportunity.status == "open":
        opportunity.status = "closed"
        db.session.commit()
        flash("Oportunidade encerrada.", "success")
    return redirect(url_for("institution_dashboard"))


@app.route("/oportunidades")
def public_opportunities():
    subject = normalize_input(request.args.get("disciplina", "").strip())
    city = normalize_input(request.args.get("cidade", "").strip())
    query = Opportunity.query.join(Institution).filter(
        Opportunity.status == "open",
        Opportunity.start_date >= datetime.utcnow().date(),
        Institution.is_active.is_(True),
        Institution.is_verified.is_(True),
    )
    if subject:
        query = query.filter(Opportunity.subject.ilike(f"%{subject}%"))
    if city:
        query = query.filter(Opportunity.city.ilike(f"%{city}%"))
    opportunities = query.order_by(
        Opportunity.start_date.asc(), Opportunity.start_time.asc()
    ).all()

    can_apply = False
    applied_opportunity_ids = []
    if current_user.is_authenticated:
        teacher = get_teacher_for_user(current_user)
        if teacher:
            can_apply = bool(teacher.aprovado)
            applied_opportunity_ids = [
                application.opportunity_id
                for application in Application.query.filter_by(teacher_id=teacher.id).all()
            ]

    return render_template(
        "opportunities.html",
        opportunities=opportunities,
        filters={"disciplina": subject, "cidade": city},
        can_apply=can_apply,
        applied_opportunity_ids=applied_opportunity_ids,
    )


@app.route("/oportunidades/<int:opportunity_id>/candidatar", methods=["POST"])
@login_required
def apply_opportunity(opportunity_id):
    opportunity = (
        Opportunity.query.join(Institution)
        .filter(
            Opportunity.id == opportunity_id,
            Opportunity.status == "open",
            Institution.is_active.is_(True),
            Institution.is_verified.is_(True),
        )
        .first_or_404()
    )
    if opportunity.start_date < datetime.utcnow().date():
        flash("Esta oportunidade já passou.", "error")
        return redirect(url_for("public_opportunities"))

    account = get_teacher_account(current_user)
    if not account:
        flash("Não foi possível vincular seu perfil de professor à sua conta. Entre em contato com o suporte.", "error")
        return redirect(url_for("public_opportunities"))

    teacher = Teacher.query.get_or_404(account.teacher_id)
    if not teacher.aprovado:
        flash("Seu perfil de professor ainda aguarda aprovação.", "error")
        return redirect(url_for("public_opportunities"))

    existing = Application.query.filter_by(
        opportunity_id=opportunity.id, teacher_id=teacher.id
    ).first()
    if existing:
        flash("Você já se candidatou a esta oportunidade.", "info")
        return redirect(url_for("public_opportunities"))

    cover_letter = normalize_input(request.form.get("cover_letter", "").strip())
    if len(cover_letter) > 1000:
        flash("A apresentação deve ter até 1.000 caracteres.", "error")
        return redirect(url_for("public_opportunities"))

    application = Application(
        opportunity_id=opportunity.id,
        teacher_id=teacher.id,
        applicant_user_id=current_user.id,
        cover_letter=cover_letter,
    )
    db.session.add(application)
    db.session.commit()
    flash("Candidatura enviada com sucesso.", "success")
    return redirect(url_for("my_applications"))


@app.route("/minhas-candidaturas")
@login_required
def my_applications():
    teacher = get_teacher_for_user(current_user)
    if not teacher:
        flash(
            "Não encontramos um perfil profissional vinculado à sua conta. "
            "Cadastre-se como professor ou entre em contato com o suporte.",
            "error",
        )
        return redirect(url_for("profile"))

    applications = (
        Application.query.filter_by(teacher_id=teacher.id)
        .order_by(Application.created_at.desc())
        .all()
    )
    stats = {
        "total": len(applications),
        "pending": sum(1 for item in applications if item.status == "pending"),
        "selected": sum(1 for item in applications if item.status == "selected"),
    }
    return render_template(
        "my_applications.html",
        teacher=teacher,
        applications=applications,
        stats=stats,
    )


def create_admin_seed():
    email = os.environ.get("INITIAL_ADMIN_EMAIL", "").strip().lower()
    password = os.environ.get("INITIAL_ADMIN_PASSWORD", "")
    legacy_admin = Admin.query.filter_by(email="admin@admin.com").first()

    if Admin.query.first():
        if legacy_admin:
            if not email or not password or len(password) < 12:
                raise RuntimeError(
                    "Foi encontrada uma conta administrativa legada. Configure "
                    "INITIAL_ADMIN_EMAIL e INITIAL_ADMIN_PASSWORD (mínimo de 12 caracteres) "
                    "para migrá-la antes de iniciar."
                )
            email_owner = Admin.query.filter_by(email=email).first()
            if email_owner and email_owner.id != legacy_admin.id:
                raise RuntimeError(
                    "INITIAL_ADMIN_EMAIL já pertence a outro administrador. "
                    "Use um e-mail exclusivo para substituir a conta legada com segurança."
                )
            legacy_admin.email = email
            legacy_admin.nome = os.environ.get("INITIAL_ADMIN_NAME", "Administrador").strip() or "Administrador"
            legacy_admin.password_hash = generate_password_hash(password, method="pbkdf2:sha256")
            db.session.commit()
            logger.warning("Credencial do administrador legado atualizada usando variáveis de ambiente.")
        return

    if not email or not password:
        logger.warning(
            "Nenhum administrador foi criado: configure INITIAL_ADMIN_EMAIL e "
            "INITIAL_ADMIN_PASSWORD para inicializar uma instalação nova."
        )
        return
    if len(password) < 12:
        logger.error("INITIAL_ADMIN_PASSWORD deve ter pelo menos 12 caracteres.")
        return

    admin = Admin(
        nome=os.environ.get("INITIAL_ADMIN_NAME", "Administrador").strip() or "Administrador",
        email=email,
        password_hash=generate_password_hash(password, method="pbkdf2:sha256"),
    )
    db.session.add(admin)
    db.session.commit()
    logger.info("Administrador inicial criado para %s.", email)



def migrate_add_evaluation_reviewer():
    inspector = inspect(db.engine)
    if "avaliacao" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("avaliacao")}
    if "avaliador_id" not in columns:
        with db.engine.begin() as conn:
            conn.execute(
                text('ALTER TABLE avaliacao ADD COLUMN avaliador_id INTEGER REFERENCES "user"(id)')
            )

    inspector = inspect(db.engine)
    constraints = inspector.get_unique_constraints("avaliacao")
    indexes = inspector.get_indexes("avaliacao")
    has_unique_pair = any(
        constraint.get("column_names") == ["professor_id", "avaliador_id"]
        for constraint in constraints
    ) or any(
        index.get("unique")
        and index.get("column_names") == ["professor_id", "avaliador_id"]
        for index in indexes
    )
    if not has_unique_pair:
        with db.engine.begin() as conn:
            conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS uq_avaliacao_professor_avaliador "
                    "ON avaliacao (professor_id, avaliador_id)"
                )
            )


def migrate_add_aprovado_column():
    try:
        columns = {column["name"] for column in inspect(db.engine).get_columns("teacher")}
        if "aprovado" not in columns:
            with db.engine.begin() as conn:
                conn.execute(
                    text("ALTER TABLE teacher ADD COLUMN aprovado BOOLEAN DEFAULT FALSE NOT NULL")
                )
            logger.info("Coluna aprovado adicionada à tabela teacher")
    except Exception as e:
        logger.error("Erro ao adicionar coluna aprovado: %s", e)


def migrate_add_formacao_columns():
    try:
        columns = {column["name"] for column in inspect(db.engine).get_columns("teacher")}
        with db.engine.begin() as conn:
            if "status_formacao" not in columns:
                conn.execute(
                    text("ALTER TABLE teacher ADD COLUMN status_formacao VARCHAR(50)")
                )
                logger.info("Coluna status_formacao adicionada à tabela teacher")
            if "detalhes_formacao" not in columns:
                conn.execute(
                    text("ALTER TABLE teacher ADD COLUMN detalhes_formacao VARCHAR(200)")
                )
                logger.info("Coluna detalhes_formacao adicionada à tabela teacher")
    except Exception as e:
        logger.error("Erro ao adicionar colunas de formação: %s", e)


with app.app_context():
    migrate_legacy_curricula()
    db.create_all()
    create_admin_seed()
    migrate_add_aprovado_column()
    migrate_add_formacao_columns()
    migrate_add_evaluation_reviewer()

if __name__ == "__main__":
    app.run(
        host=os.environ.get("FLASK_RUN_HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", "5000")),
        debug=False,
    )
