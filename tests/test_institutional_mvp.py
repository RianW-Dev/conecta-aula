import os
from datetime import datetime, timedelta

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["SECRET_KEY"] = "conecta-aula-test-secret"
os.environ["INITIAL_ADMIN_EMAIL"] = "admin-test@conectaaula.local"
os.environ["INITIAL_ADMIN_PASSWORD"] = "Local-Test-Admin-Password-2026!"

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
import app as ca


ca.app.config.update(
    TESTING=True,
    WTF_CSRF_ENABLED=False,
    SESSION_COOKIE_SECURE=False,
    RATELIMIT_ENABLED=False,
)

ca.limiter.enabled = False


@pytest.fixture(autouse=True)
def reset_database():
    with ca.app.app_context():
        ca.db.session.remove()
        ca.db.drop_all()
        ca.db.create_all()
        ca.create_admin_seed()
    yield
    with ca.app.app_context():
        ca.db.session.remove()
        ca.db.drop_all()


def register_institution(client, email="escola@exemplo.com"):
    response = client.post(
        "/instituicoes/cadastro",
        data={
            "name": "Escola Exemplo",
            "email": email,
            "phone": "(83) 3333-4444",
            "city": "Campina Grande",
            "state": "PB",
            "password": "Institution-Password-2026!",
            "confirmation": "Institution-Password-2026!",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    with ca.app.app_context():
        return ca.Institution.query.filter_by(email=email).first().id


def publish_opportunity(client):
    date = (datetime.utcnow().date() + timedelta(days=5)).isoformat()
    response = client.post(
        "/instituicoes/oportunidades/nova",
        data={
            "title": "Professor substituto de Matemática",
            "subject": "Matemática",
            "description": "Substituição para turmas do ensino fundamental.",
            "city": "Campina Grande",
            "state": "PB",
            "modality": "presencial",
            "start_date": date,
            "start_time": "07:00",
            "end_time": "11:00",
            "remuneration": "180.00",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    with ca.app.app_context():
        return ca.Opportunity.query.order_by(ca.Opportunity.id.desc()).first().id


def verify_institution(institution_id):
    admin = ca.app.test_client()
    with ca.app.app_context():
        admin_user = ca.Admin.query.filter_by(email=os.environ["INITIAL_ADMIN_EMAIL"]).first()
        admin_id = admin_user.id
    with admin.session_transaction() as session:
        session["admin_id"] = admin_id
    response = admin.post(
        f"/admin/instituicoes/{institution_id}/verificar",
        follow_redirects=True,
    )
    assert response.status_code == 200
    return admin


def test_institution_can_register_and_publish_but_needs_verification():
    institution_client = ca.app.test_client()
    institution_id = register_institution(institution_client)
    opportunity_id = publish_opportunity(institution_client)

    response = ca.app.test_client().get("/oportunidades")
    assert response.status_code == 200
    assert b"Professor substituto de Matem" not in response.data

    verify_institution(institution_id)
    response = ca.app.test_client().get("/oportunidades")
    assert response.status_code == 200
    assert b"Professor substituto de Matem" in response.data

    with ca.app.app_context():
        opportunity = ca.Opportunity.query.get(opportunity_id)
        assert opportunity.status == "open"


def test_approved_teacher_can_apply_and_institution_can_select():
    institution_client = ca.app.test_client()
    institution_id = register_institution(institution_client, "gestao@exemplo.com")
    opportunity_id = publish_opportunity(institution_client)
    verify_institution(institution_id)

    with ca.app.app_context():
        teacher_user = ca.User(
            nome="Joana Professora",
            email="joana@exemplo.com",
            password_hash=ca.generate_password_hash(
                "Teacher-Password-2026!", method="pbkdf2:sha256"
            ),
        )
        teacher = ca.Teacher(
            nome="Joana Professora",
            materias="Matemática",
            cidade="Campina Grande",
            modalidade="presencial",
            disponibilidade="Manhã",
            contato="(83) 99999-0000",
            aprovado=True,
            status_formacao="formado",
            detalhes_formacao="Licenciatura em Matemática",
        )
        ca.db.session.add_all([teacher_user, teacher])
        ca.db.session.flush()
        ca.db.session.add(
            ca.TeacherAccount(user_id=teacher_user.id, teacher_id=teacher.id)
        )
        ca.db.session.commit()
        teacher_id = teacher.id

    teacher_client = ca.app.test_client()
    login = teacher_client.post(
        "/login",
        data={"email": "joana@exemplo.com", "password": "Teacher-Password-2026!"},
        follow_redirects=True,
    )
    assert login.status_code == 200

    applied = teacher_client.post(
        f"/oportunidades/{opportunity_id}/candidatar",
        data={"cover_letter": "Tenho disponibilidade e experiência com a disciplina."},
        follow_redirects=True,
    )
    assert applied.status_code == 200
    assert b"Candidatura enviada com sucesso" in applied.data

    teacher_dashboard = teacher_client.get("/minhas-candidaturas")
    assert teacher_dashboard.status_code == 200
    assert b"Professor substituto de Matem" in teacher_dashboard.data
    assert b"Em an" in teacher_dashboard.data
    assert b"Escola Exemplo" in teacher_dashboard.data

    public_listing = teacher_client.get("/oportunidades")
    assert "Você já se candidatou".encode("utf-8") in public_listing.data
    assert b"Tenho interesse" not in public_listing.data

    school_client = ca.app.test_client()
    with school_client.session_transaction() as session:
        session["institution_id"] = institution_id
    applications = school_client.get(
        f"/instituicoes/oportunidades/{opportunity_id}/candidaturas"
    )
    assert applications.status_code == 200
    assert b"Joana Professora" in applications.data
    assert b"joana@exemplo.com" in applications.data

    with ca.app.app_context():
        application = ca.Application.query.filter_by(
            opportunity_id=opportunity_id, teacher_id=teacher_id
        ).first()
        application_id = application.id

    selected = school_client.post(
        f"/instituicoes/candidaturas/{application_id}/status",
        data={"status": "selected"},
        follow_redirects=True,
    )
    assert selected.status_code == 200

    with ca.app.app_context():
        opportunity = ca.Opportunity.query.get(opportunity_id)
        application = ca.Application.query.get(application_id)
        assert opportunity.status == "filled"
        assert application.status == "selected"

    teacher_dashboard = teacher_client.get("/minhas-candidaturas")
    assert teacher_dashboard.status_code == 200
    assert b"Selecionado" in teacher_dashboard.data


def test_institution_cannot_manage_another_institutions_opportunity():
    first_client = ca.app.test_client()
    first_id = register_institution(first_client, "primeira@exemplo.com")
    opportunity_id = publish_opportunity(first_client)

    second_client = ca.app.test_client()
    second_id = register_institution(second_client, "segunda@exemplo.com")
    with second_client.session_transaction() as session:
        session["institution_id"] = second_id

    response = second_client.get(
        f"/instituicoes/oportunidades/{opportunity_id}/candidaturas"
    )
    assert response.status_code == 404



def test_my_applications_requires_login():
    response = ca.app.test_client().get("/minhas-candidaturas")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]

def test_admin_dashboard_and_institution_activation_controls():
    institution_client = ca.app.test_client()
    institution_id = register_institution(
        institution_client, "painel@escolaexemplo.com"
    )
    publish_opportunity(institution_client)
    admin = verify_institution(institution_id)

    dashboard = admin.get("/admin/dashboard")
    assert dashboard.status_code == 200
    assert "Visão geral da plataforma".encode("utf-8") in dashboard.data
    assert "Instituições cadastradas".encode("utf-8") in dashboard.data
    assert b"Escola Exemplo" in dashboard.data
    assert b"Professor substituto de Matem" in dashboard.data

    public_listing = ca.app.test_client().get("/oportunidades")
    assert b"Professor substituto de Matem" in public_listing.data

    deactivated = admin.post(
        f"/admin/instituicoes/{institution_id}/status",
        data={"status": "inactive"},
        follow_redirects=True,
    )
    assert deactivated.status_code == 200

    with ca.app.app_context():
        institution = ca.Institution.query.get(institution_id)
        assert institution.is_active is False
        assert institution.is_verified is True

    public_listing = ca.app.test_client().get("/oportunidades")
    assert b"Professor substituto de Matem" not in public_listing.data

    reactivated = admin.post(
        f"/admin/instituicoes/{institution_id}/status",
        data={"status": "active"},
        follow_redirects=True,
    )
    assert reactivated.status_code == 200

    with ca.app.app_context():
        institution = ca.Institution.query.get(institution_id)
        assert institution.is_active is True
        assert institution.is_verified is True

    public_listing = ca.app.test_client().get("/oportunidades")
    assert b"Professor substituto de Matem" in public_listing.data


def test_admin_routes_require_admin_session():
    client = ca.app.test_client()
    dashboard = client.get("/admin/dashboard")
    institutions = client.get("/admin/instituicoes")
    assert dashboard.status_code == 302
    assert institutions.status_code == 302

def test_institution_solutions_page_and_commercial_contact_prefill():
    client = ca.app.test_client()

    page = client.get("/para-instituicoes")
    assert page.status_code == 200
    assert "Comece pelo piloto".encode("utf-8") in page.data
    assert b"Plano pago em estudo" in page.data
    assert "Não há cobrança".encode("utf-8") in page.data

    contact = client.get(
        "/contato?tipo=interesse_comercial&assunto=Interesse%20no%20plano%20Essencial"
    )
    assert contact.status_code == 200
    assert b"Interesse comercial / planos institucionais" in contact.data
    assert b"Interesse no plano Essencial" in contact.data

    submitted = client.post(
        "/contato",
        data={
            "nome": "Marina Gestora",
            "email": "marina@escolaexemplo.com",
            "tipo": "interesse_comercial",
            "assunto": "Quero conhecer o plano Essencial",
            "mensagem": "Gostaria de participar do piloto institucional.",
        },
        follow_redirects=True,
    )
    assert submitted.status_code == 200
    assert "Mensagem enviada com sucesso".encode("utf-8") in submitted.data

    with ca.app.app_context():
        inquiry = ca.Mensagem.query.filter_by(
            email="marina@escolaexemplo.com",
            tipo="interesse_comercial",
        ).first()
        assert inquiry is not None
        admin_id = ca.Admin.query.filter_by(
            email=os.environ["INITIAL_ADMIN_EMAIL"]
        ).first().id

    admin = ca.app.test_client()
    with admin.session_transaction() as session:
        session["admin_id"] = admin_id

    dashboard = admin.get("/admin/dashboard")
    assert dashboard.status_code == 200
    assert "Interesses comerciais novos".encode("utf-8") in dashboard.data

    inbox = admin.get("/admin/mensagens?tipo=interesse_comercial")
    assert inbox.status_code == 200
    assert "Quero conhecer o plano Essencial".encode("utf-8") in inbox.data

def test_local_preview_seed_script_is_valid_and_guarded():
    from pathlib import Path

    script_path = Path(__file__).resolve().parents[1] / "scripts" / "seed_preview.py"
    source = script_path.read_text(encoding="utf-8")
    compile(source, str(script_path), "exec")
    assert 'os.environ.get("CONECTA_PREVIEW") != "1"' in source



def test_teacher_profiles_are_never_linked_by_name_automatically():
    with ca.app.app_context():
        user = ca.User(
            nome="Professor Legado",
            email="legado@exemplo.com",
            password_hash=ca.generate_password_hash("Legacy-Password-2026!"),
        )
        teacher = ca.Teacher(nome="Professor Legado", materias="Matemática", aprovado=True)
        ca.db.session.add_all([user, teacher])
        ca.db.session.commit()

        assert ca.get_teacher_account(user) is None
        assert ca.get_teacher_for_user(user) is None
        assert user.is_teacher is False


def test_teacher_search_and_public_profile_require_login():
    with ca.app.app_context():
        teacher = ca.Teacher(
            nome="Professor Público",
            materias="Matemática",
            cidade="Campina Grande",
            modalidade="online",
            aprovado=True,
        )
        ca.db.session.add(teacher)
        ca.db.session.commit()
        teacher_id = teacher.id

    client = ca.app.test_client()
    search = client.get("/teachers")
    profile = client.get(f"/professor/{teacher_id}")

    assert search.status_code == 302
    assert "/login" in search.headers["Location"]
    assert profile.status_code == 302
    assert "/login" in profile.headers["Location"]


def test_login_ignores_external_next_redirect():
    with ca.app.app_context():
        user = ca.User(
            nome="Usuário Teste",
            email="redirect@exemplo.com",
            password_hash=ca.generate_password_hash("Redirect-Password-2026!"),
        )
        ca.db.session.add(user)
        ca.db.session.commit()

    client = ca.app.test_client()
    response = client.post(
        "/login?next=https://attacker.example",
        data={"email": "redirect@exemplo.com", "password": "Redirect-Password-2026!"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")


def test_contact_form_enforces_csrf_when_enabled():
    original = ca.app.config.get("WTF_CSRF_ENABLED", True)
    ca.app.config["WTF_CSRF_ENABLED"] = True
    client = ca.app.test_client()
    payload = {
        "nome": "Contato Teste",
        "email": "contato@exemplo.com",
        "assunto": "Teste CSRF",
        "mensagem": "Mensagem de teste.",
    }
    try:
        rejected = client.post("/contato", data=payload)
        assert rejected.status_code == 400

        page = client.get("/contato")
        import re
        match = re.search(rb'name="csrf_token" value="([^"]+)"', page.data)
        assert match is not None
        payload["csrf_token"] = match.group(1).decode()
        accepted = client.post("/contato", data=payload)
        assert accepted.status_code == 200
        assert "Mensagem enviada com sucesso".encode("utf-8") in accepted.data
    finally:
        ca.app.config["WTF_CSRF_ENABLED"] = original



def test_curriculum_download_is_private_and_scoped_to_owner_and_applicant_school(tmp_path):
    from pathlib import Path

    root = tmp_path / "private"
    curriculum_dir = root / "curriculos"
    curriculum_dir.mkdir(parents=True)
    pdf_path = curriculum_dir / "curriculo.pdf"
    pdf_path.write_bytes(b"%PDF-1.4\nprivate test file")

    old_root = ca.app.config["UPLOAD_ROOT"]
    ca.app.config["UPLOAD_ROOT"] = str(root)
    try:
        with ca.app.app_context():
            admin = ca.Admin.query.filter_by(email=os.environ["INITIAL_ADMIN_EMAIL"]).first()
            teacher_user = ca.User(
                nome="Docente com currículo",
                email="docente-cv@exemplo.com",
                password_hash=ca.generate_password_hash("Teacher-CV-Password-2026!"),
            )
            teacher = ca.Teacher(
                nome="Docente com currículo",
                materias="Matemática",
                aprovado=True,
                curriculo="curriculos/curriculo.pdf",
            )
            institution = ca.Institution(
                name="Escola do Currículo",
                email="escola-cv@exemplo.com",
                phone="(83) 3333-4444",
                city="Campina Grande",
                state="PB",
                password_hash=ca.generate_password_hash("Institution-CV-Password-2026!"),
                is_active=True,
                is_verified=True,
            )
            other_user = ca.User(
                nome="Outro usuário",
                email="outro-cv@exemplo.com",
                password_hash=ca.generate_password_hash("Other-CV-Password-2026!"),
            )
            ca.db.session.add_all([teacher_user, teacher, institution, other_user])
            ca.db.session.flush()
            ca.db.session.add(ca.TeacherAccount(user_id=teacher_user.id, teacher_id=teacher.id))
            opportunity = ca.Opportunity(
                institution_id=institution.id,
                title="Vaga de Matemática",
                subject="Matemática",
                description="Candidatura autorizada.",
                city="Campina Grande",
                state="PB",
                modality="presencial",
                start_date=(datetime.utcnow() + timedelta(days=5)).date(),
                start_time=datetime.strptime("07:00", "%H:%M").time(),
                end_time=datetime.strptime("11:00", "%H:%M").time(),
            )
            ca.db.session.add(opportunity)
            ca.db.session.flush()
            ca.db.session.add(ca.Application(
                opportunity_id=opportunity.id,
                teacher_id=teacher.id,
                applicant_user_id=teacher_user.id,
            ))
            ca.db.session.commit()
            teacher_id = teacher.id
            institution_id = institution.id
            admin_id = admin.id

        owner = ca.app.test_client()
        owner.post("/login", data={
            "email": "docente-cv@exemplo.com",
            "password": "Teacher-CV-Password-2026!",
        })
        assert owner.get(f"/curriculos/{teacher_id}").status_code == 200

        other = ca.app.test_client()
        other.post("/login", data={
            "email": "outro-cv@exemplo.com",
            "password": "Other-CV-Password-2026!",
        })
        assert other.get(f"/curriculos/{teacher_id}").status_code == 404

        anonymous = ca.app.test_client()
        assert anonymous.get(f"/curriculos/{teacher_id}").status_code == 404

        school = ca.app.test_client()
        with school.session_transaction() as session:
            session["institution_id"] = institution_id
        assert school.get(f"/curriculos/{teacher_id}").status_code == 200

        admin_client = ca.app.test_client()
        with admin_client.session_transaction() as session:
            session["admin_id"] = admin_id
        assert admin_client.get(f"/curriculos/{teacher_id}").status_code == 200
    finally:
        ca.app.config["UPLOAD_ROOT"] = old_root


def test_admin_message_body_is_rendered_as_escaped_text():
    client = ca.app.test_client()
    with ca.app.app_context():
        admin = ca.Admin.query.filter_by(email=os.environ["INITIAL_ADMIN_EMAIL"]).first()
        message = ca.Mensagem(
            nome="Remetente Teste",
            email="remetente@exemplo.com",
            assunto="Conteúdo recebido",
            mensagem="<script>alert('xss')</script>",
        )
        ca.db.session.add(message)
        ca.db.session.commit()
        admin_id = admin.id
        message_id = message.id

    with client.session_transaction() as session:
        session["admin_id"] = admin_id

    response = client.get(f"/admin/mensagem/{message_id}")
    assert response.status_code == 200
    assert b"<script>alert('xss')</script>" not in response.data
    assert b"&lt;script&gt;alert(&#39;xss&#39;)&lt;/script&gt;" in response.data


def test_application_endpoint_rejects_unverified_or_inactive_institutions():
    institution_client = ca.app.test_client()
    institution_id = register_institution(institution_client, "pendente@exemplo.com")
    opportunity_id = publish_opportunity(institution_client)

    with ca.app.app_context():
        user = ca.User(
            nome="Docente Candidato",
            email="candidato@exemplo.com",
            password_hash=ca.generate_password_hash(
                "Candidate-Password-2026!", method="pbkdf2:sha256"
            ),
        )
        teacher = ca.Teacher(
            nome="Docente Candidato",
            materias="Matemática",
            cidade="Campina Grande",
            modalidade="presencial",
            disponibilidade="Manhã",
            contato="(83) 99999-1111",
            aprovado=True,
        )
        ca.db.session.add_all([user, teacher])
        ca.db.session.flush()
        ca.db.session.add(ca.TeacherAccount(user_id=user.id, teacher_id=teacher.id))
        ca.db.session.commit()

    teacher_client = ca.app.test_client()
    teacher_client.post(
        "/login",
        data={"email": "candidato@exemplo.com", "password": "Candidate-Password-2026!"},
    )

    hidden = teacher_client.post(f"/oportunidades/{opportunity_id}/candidatar")
    assert hidden.status_code == 404
    with ca.app.app_context():
        assert ca.Application.query.filter_by(opportunity_id=opportunity_id).count() == 0

    with ca.app.app_context():
        institution = ca.Institution.query.get(institution_id)
        institution.is_verified = True
        ca.db.session.commit()

    visible = teacher_client.post(f"/oportunidades/{opportunity_id}/candidatar")
    assert visible.status_code == 302
    with ca.app.app_context():
        application = ca.Application.query.filter_by(opportunity_id=opportunity_id).first()
        assert application is not None
        ca.Institution.query.filter_by(id=institution_id).update({"is_active": False})
        ca.db.session.commit()

    blocked_after_deactivation = teacher_client.post(
        f"/oportunidades/{opportunity_id}/candidatar"
    )
    assert blocked_after_deactivation.status_code == 404


def test_deleting_teacher_cleans_related_application_and_account_links():
    with ca.app.app_context():
        admin = ca.Admin.query.filter_by(email=os.environ["INITIAL_ADMIN_EMAIL"]).first()
        teacher_user = ca.User(
            nome="Docente Removido",
            email="removido@exemplo.com",
            password_hash=ca.generate_password_hash("Removed-Password-2026!"),
        )
        teacher = ca.Teacher(nome="Docente Removido", materias="Matemática")
        ca.db.session.add_all([teacher_user, teacher])
        ca.db.session.flush()
        ca.db.session.add(ca.TeacherAccount(user_id=teacher_user.id, teacher_id=teacher.id))
        institution = ca.Institution(
            name="Escola para teste",
            email="escola-delete@exemplo.com",
            phone="(83) 3333-4444",
            city="Campina Grande",
            state="PB",
            password_hash=ca.generate_password_hash("School-Delete-Password-2026!"),
        )
        ca.db.session.add(institution)
        ca.db.session.flush()
        opportunity = ca.Opportunity(
            institution_id=institution.id,
            title="Aula",
            subject="Matemática",
            description="Teste",
            city="Campina Grande",
            state="PB",
            modality="presencial",
            start_date=(datetime.utcnow() + timedelta(days=2)).date(),
            start_time=datetime.strptime("08:00", "%H:%M").time(),
            end_time=datetime.strptime("10:00", "%H:%M").time(),
        )
        ca.db.session.add(opportunity)
        ca.db.session.flush()
        application = ca.Application(
            opportunity_id=opportunity.id,
            teacher_id=teacher.id,
            applicant_user_id=teacher_user.id,
        )
        ca.db.session.add(application)
        teacher_id = teacher.id
        admin_id = admin.id
        ca.db.session.commit()

    client = ca.app.test_client()
    with client.session_transaction() as session:
        session["admin_id"] = admin_id
    response = client.post(f"/admin/remove/{teacher_id}")
    assert response.status_code == 302

    with ca.app.app_context():
        assert ca.TeacherAccount.query.filter_by(teacher_id=teacher_id).first() is None
        assert ca.Application.query.filter_by(teacher_id=teacher_id).first() is None


def test_legacy_teacher_columns_migrate():
    with ca.app.app_context():
        ca.db.drop_all()
        with ca.db.engine.begin() as conn:
            conn.execute(
                ca.text(
                    "CREATE TABLE teacher (id INTEGER PRIMARY KEY, nome VARCHAR(60) NOT NULL)"
                )
            )

        ca.migrate_add_aprovado_column()
        ca.migrate_add_formacao_columns()
        columns = {
            column["name"]
            for column in ca.inspect(ca.db.engine).get_columns("teacher")
        }

        assert "aprovado" in columns
        assert "status_formacao" in columns
        assert "detalhes_formacao" in columns


def test_security_headers_are_present_on_public_pages():
    response = ca.app.test_client().get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "frame-ancestors 'self'" in response.headers["Content-Security-Policy"]


def test_profile_upload_rejects_a_text_file_disguised_as_png(tmp_path):
    from io import BytesIO

    user_uploads = tmp_path / "profile_pics"
    user_uploads.mkdir()
    original_folder = ca.app.config["USER_PROFILE_PICS_FOLDER"]
    ca.app.config["USER_PROFILE_PICS_FOLDER"] = str(user_uploads)
    try:
        with ca.app.app_context():
            user = ca.User(
                nome="Conta com upload",
                email="upload@exemplo.com",
                password_hash=ca.generate_password_hash("Upload-Password-2026!"),
            )
            ca.db.session.add(user)
            ca.db.session.commit()

        client = ca.app.test_client()
        client.post(
            "/login",
            data={"email": "upload@exemplo.com", "password": "Upload-Password-2026!"},
        )
        response = client.post(
            "/profile",
            data={
                "nome": "Conta com upload",
                "bio": "",
                "cidade": "Campina Grande",
                "profile_pic": (BytesIO(b"<html>not an image</html>"), "avatar.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        assert response.status_code == 200
        with ca.app.app_context():
            user = ca.User.query.filter_by(email="upload@exemplo.com").first()
            assert user.profile_pic is None
        assert list(user_uploads.iterdir()) == []
    finally:
        ca.app.config["USER_PROFILE_PICS_FOLDER"] = original_folder


def test_admin_password_reset_endpoint_is_disabled_until_email_delivery_exists():
    with ca.app.app_context():
        admin = ca.Admin.query.filter_by(email=os.environ["INITIAL_ADMIN_EMAIL"]).first()
        original_hash = admin.password_hash
        admin.reset_token = "old-valid-token"
        admin.reset_token_expiry = datetime.utcnow() + timedelta(hours=1)
        ca.db.session.commit()

    response = ca.app.test_client().post(
        "/admin/reset-password/old-valid-token",
        data={"senha": "New-Strong-Password-2026!", "confirmacao": "New-Strong-Password-2026!"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "redefinição automática".encode("utf-8") in response.data
    with ca.app.app_context():
        admin = ca.Admin.query.filter_by(email=os.environ["INITIAL_ADMIN_EMAIL"]).first()
        assert admin.password_hash == original_hash


def test_stale_admin_session_does_not_loop_between_dashboard_and_login():
    client = ca.app.test_client()
    with client.session_transaction() as session:
        session["admin_id"] = 999999

    dashboard = client.get("/admin/dashboard")
    assert dashboard.status_code == 302
    assert dashboard.headers["Location"].endswith("/admin/login")

    login_page = client.get(dashboard.headers["Location"])
    assert login_page.status_code == 200
    assert b"Entrar" in login_page.data or b"Login" in login_page.data


def test_admin_cannot_remove_the_last_administrator():
    with ca.app.app_context():
        admin = ca.Admin.query.filter_by(email=os.environ["INITIAL_ADMIN_EMAIL"]).first()
        admin_id = admin.id
    client = ca.app.test_client()
    with client.session_transaction() as session:
        session["admin_id"] = admin_id

    response = client.post(f"/admin/remover-admin/{admin_id}", follow_redirects=True)
    assert response.status_code == 200
    assert "último administrador".encode("utf-8") in response.data
    with ca.app.app_context():
        assert ca.Admin.query.get(admin_id) is not None


def test_admin_removal_no_longer_depends_on_legacy_fixed_email():
    with ca.app.app_context():
        current_admin = ca.Admin.query.filter_by(email=os.environ["INITIAL_ADMIN_EMAIL"]).first()
        legacy_named_admin = ca.Admin(
            nome="Conta Antiga",
            email="admin@admin.com",
            password_hash=ca.generate_password_hash("Legacy-Admin-Password-2026!"),
        )
        ca.db.session.add(legacy_named_admin)
        ca.db.session.commit()
        current_id = current_admin.id
        legacy_id = legacy_named_admin.id

    client = ca.app.test_client()
    with client.session_transaction() as session:
        session["admin_id"] = current_id
    response = client.post(f"/admin/remover-admin/{legacy_id}", follow_redirects=True)
    assert response.status_code == 200
    with ca.app.app_context():
        assert ca.Admin.query.get(legacy_id) is None
        assert ca.Admin.query.get(current_id) is not None


def test_admin_can_manually_link_legacy_teacher_to_confirmed_email_account():
    with ca.app.app_context():
        user = ca.User(
            nome="Professor da Base Antiga",
            email="legado-vinculo@exemplo.com",
            password_hash=ca.generate_password_hash("Legacy-Link-Password-2026!"),
        )
        teacher = ca.Teacher(
            nome="Professor da Base Antiga",
            materias="Matemática",
            cidade="Campina Grande",
            aprovado=True,
        )
        ca.db.session.add_all([user, teacher])
        ca.db.session.commit()
        user_id = user.id
        teacher_id = teacher.id
        admin_id = ca.Admin.query.filter_by(email=os.environ["INITIAL_ADMIN_EMAIL"]).first().id

    admin = ca.app.test_client()
    with admin.session_transaction() as session:
        session["admin_id"] = admin_id

    without_confirmation = admin.post(
        f"/admin/criar-conta-professor/{teacher_id}",
        data={"mode": "link", "email": "legado-vinculo@exemplo.com"},
        follow_redirects=True,
    )
    assert "verifiquei com o professor".encode("utf-8") in without_confirmation.data
    with ca.app.app_context():
        assert ca.TeacherAccount.query.filter_by(teacher_id=teacher_id).first() is None

    linked = admin.post(
        f"/admin/criar-conta-professor/{teacher_id}",
        data={
            "mode": "link",
            "email": "legado-vinculo@exemplo.com",
            "confirm_identity": "yes",
        },
        follow_redirects=True,
    )
    assert linked.status_code == 200
    with ca.app.app_context():
        account = ca.TeacherAccount.query.filter_by(teacher_id=teacher_id).first()
        assert account is not None
        assert account.user_id == user_id


def test_admin_cannot_create_second_user_for_teacher_with_existing_same_name():
    with ca.app.app_context():
        existing_user = ca.User(
            nome="Nome Duplicado",
            email="primeira-conta@exemplo.com",
            password_hash=ca.generate_password_hash("Duplicate-User-Password-2026!"),
        )
        teacher = ca.Teacher(nome="Nome Duplicado", materias="Matemática")
        ca.db.session.add_all([existing_user, teacher])
        ca.db.session.commit()
        teacher_id = teacher.id
        admin_id = ca.Admin.query.filter_by(email=os.environ["INITIAL_ADMIN_EMAIL"]).first().id

    admin = ca.app.test_client()
    with admin.session_transaction() as session:
        session["admin_id"] = admin_id
    response = admin.post(
        f"/admin/criar-conta-professor/{teacher_id}",
        data={
            "mode": "create",
            "email": "segunda-conta@exemplo.com",
            "password": "Second-Account-Password-2026!",
            "confirm_password": "Second-Account-Password-2026!",
        },
        follow_redirects=True,
    )
    assert "Já existe uma conta com este nome".encode("utf-8") in response.data
    with ca.app.app_context():
        assert ca.TeacherAccount.query.filter_by(teacher_id=teacher_id).first() is None
        assert ca.User.query.filter_by(email="segunda-conta@exemplo.com").first() is None


def test_admin_dashboard_offers_explicit_link_for_legacy_teacher_profile():
    with ca.app.app_context():
        admin_id = ca.Admin.query.filter_by(email=os.environ["INITIAL_ADMIN_EMAIL"]).first().id
        teacher = ca.Teacher(
            nome="Docente sem conta",
            materias="História",
            cidade="Campina Grande",
            aprovado=False,
        )
        ca.db.session.add(teacher)
        ca.db.session.commit()
        teacher_id = teacher.id

    client = ca.app.test_client()
    with client.session_transaction() as session:
        session["admin_id"] = admin_id
    response = client.get("/admin/dashboard")
    assert response.status_code == 200
    assert f"/admin/criar-conta-professor/{teacher_id}".encode() in response.data
    assert b"Vincular conta" in response.data


def test_render_client_ip_uses_cloudflare_validated_header():
    original = ca.is_production
    ca.is_production = True
    try:
        with ca.app.test_request_context(
            "/",
            headers={
                "CF-Connecting-IP": "203.0.113.42",
                "X-Forwarded-For": "198.51.100.77",
            },
            environ_base={"REMOTE_ADDR": "127.0.0.1"},
        ):
            assert ca.get_client_ip() == "203.0.113.42"

        with ca.app.test_request_context(
            "/",
            headers={
                "CF-Connecting-IP": "not-an-ip",
                "X-Forwarded-For": "198.51.100.77",
            },
            environ_base={"REMOTE_ADDR": "127.0.0.1"},
        ):
            assert ca.get_client_ip() == "127.0.0.1"
    finally:
        ca.is_production = original


def test_contact_rejects_invalid_email_and_oversized_fields():
    client = ca.app.test_client()
    response = client.post(
        "/contato",
        data={
            "nome": "Pessoa Teste",
            "email": "nao-e-um-email",
            "assunto": "Contato",
            "mensagem": "Mensagem válida.",
        },
    )
    assert response.status_code == 200
    with ca.app.app_context():
        assert ca.Mensagem.query.count() == 0

    response = client.post(
        "/contato",
        data={
            "nome": "Pessoa Teste",
            "email": "pessoa@exemplo.com",
            "assunto": "Contato",
            "mensagem": "x" * 5001,
        },
    )
    assert response.status_code == 200
    with ca.app.app_context():
        assert ca.Mensagem.query.count() == 0


def test_user_cannot_rate_self_or_submit_duplicate_teacher_reviews():
    with ca.app.app_context():
        teacher_user = ca.User(
            nome="Professor avaliador",
            email="professor-avaliador@exemplo.com",
            password_hash=ca.generate_password_hash("Teacher-Rating-Password-2026!"),
        )
        other_user = ca.User(
            nome="Aluno avaliador",
            email="aluno-avaliador@exemplo.com",
            password_hash=ca.generate_password_hash("Student-Rating-Password-2026!"),
        )
        teacher = ca.Teacher(
            nome="Professor avaliador",
            materias="Matemática",
            aprovado=True,
            contato="83999999999",
        )
        ca.db.session.add_all([teacher_user, other_user, teacher])
        ca.db.session.flush()
        ca.db.session.add(ca.TeacherAccount(user_id=teacher_user.id, teacher_id=teacher.id))
        teacher_id = teacher.id
        ca.db.session.commit()

    owner = ca.app.test_client()
    owner.post(
        "/login",
        data={
            "email": "professor-avaliador@exemplo.com",
            "password": "Teacher-Rating-Password-2026!",
        },
    )
    own_review = owner.post(
        f"/professor/{teacher_id}",
        data={"nota": "5", "comentario": "Autoavaliação"},
        follow_redirects=True,
    )
    assert own_review.status_code == 200

    with ca.app.app_context():
        assert ca.Avaliacao.query.filter_by(professor_id=teacher_id).count() == 0

    student = ca.app.test_client()
    student.post(
        "/login",
        data={
            "email": "aluno-avaliador@exemplo.com",
            "password": "Student-Rating-Password-2026!",
        },
    )
    first = student.post(
        f"/professor/{teacher_id}",
        data={"nota": "5", "comentario": "Boa experiência."},
        follow_redirects=True,
    )
    second = student.post(
        f"/professor/{teacher_id}",
        data={"nota": "1", "comentario": "Tentativa duplicada."},
        follow_redirects=True,
    )
    assert first.status_code == 200
    assert second.status_code == 200
    with ca.app.app_context():
        reviews = ca.Avaliacao.query.filter_by(
            professor_id=teacher_id, avaliador_id=ca.User.query.filter_by(
                email="aluno-avaliador@exemplo.com"
            ).first().id
        ).all()
        assert len(reviews) == 1
        assert reviews[0].nota == 5


def test_legacy_evaluation_table_migration_adds_nullable_reviewer_and_unique_index():
    with ca.app.app_context():
        ca.db.session.remove()
        with ca.db.engine.begin() as conn:
            conn.execute(ca.text("DROP TABLE avaliacao"))
            legacy_datetime_type = (
                "TIMESTAMP" if ca.db.engine.dialect.name == "postgresql" else "DATETIME"
            )
            conn.execute(
                ca.text(
                    "CREATE TABLE avaliacao ("
                    "id INTEGER PRIMARY KEY, "
                    "professor_id INTEGER NOT NULL, "
                    "nota INTEGER NOT NULL, "
                    "comentario VARCHAR(500), "
                    f"data {legacy_datetime_type})"
                )
            )

        ca.migrate_add_evaluation_reviewer()
        inspector = ca.inspect(ca.db.engine)
        columns = {column["name"] for column in inspector.get_columns("avaliacao")}
        indexes = inspector.get_indexes("avaliacao")
        constraints = inspector.get_unique_constraints("avaliacao")
        assert "avaliador_id" in columns
        assert any(
            index.get("unique")
            and index.get("column_names") == ["professor_id", "avaliador_id"]
            for index in indexes
        ) or any(
            constraint.get("column_names") == ["professor_id", "avaliador_id"]
            for constraint in constraints
        )


def test_logout_endpoints_are_post_only():
    client = ca.app.test_client()
    assert client.get("/logout").status_code == 405
    assert client.get("/instituicoes/logout").status_code == 405
    assert client.get("/admin/logout").status_code == 405


def test_admin_message_detail_get_does_not_mark_message_as_read():
    with ca.app.app_context():
        message = ca.Mensagem(
            nome="Remetente",
            email="remetente@exemplo.com",
            assunto="Mensagem pendente",
            mensagem="Conteúdo da mensagem.",
            lida=False,
        )
        admin = ca.Admin.query.filter_by(email=os.environ["INITIAL_ADMIN_EMAIL"]).first()
        ca.db.session.add(message)
        ca.db.session.commit()
        message_id = message.id
        admin_id = admin.id

    client = ca.app.test_client()
    with client.session_transaction() as session:
        session["admin_id"] = admin_id
    response = client.get(f"/admin/mensagem/{message_id}")
    assert response.status_code == 200
    with ca.app.app_context():
        assert ca.db.session.get(ca.Mensagem, message_id).lida is False


def test_private_curriculum_cleanup_rejects_paths_outside_upload_root(tmp_path):
    root = tmp_path / "private"
    outside = tmp_path / "outside.pdf"
    root.mkdir()
    outside.write_bytes(b"keep")
    old_root = ca.app.config["UPLOAD_ROOT"]
    ca.app.config["UPLOAD_ROOT"] = str(root)
    try:
        ca.remove_private_curriculum(str(outside))
        assert outside.exists()
        candidate = root / "curriculos" / "old.pdf"
        candidate.parent.mkdir()
        candidate.write_bytes(b"%PDF-1.4")
        ca.remove_private_curriculum("curriculos/old.pdf")
        assert not candidate.exists()
    finally:
        ca.app.config["UPLOAD_ROOT"] = old_root




def test_security_policy_disallows_inline_scripts_and_handlers():
    response = ca.app.test_client().get("/")
    policy = response.headers["Content-Security-Policy"]
    script_policy = next(
        part.strip() for part in policy.split(";")
        if part.strip().startswith("script-src")
    )
    assert "'unsafe-inline'" not in script_policy
    assert script_policy == "script-src 'self'"

    template_root = Path(__file__).resolve().parents[1] / "templates"
    import re
    inline_script = re.compile(r"<script\b(?![^>]*\bsrc=)", re.IGNORECASE)
    inline_handler = re.compile(
        r"\son(?:click|submit|change|keyup|keydown|input)\s*=",
        re.IGNORECASE,
    )
    for template in template_root.glob("*.html"):
        source = template.read_text(encoding="utf-8")
        assert not inline_script.search(source), template.name
        assert not inline_handler.search(source), template.name


def test_teacher_curriculum_replacement_removes_old_file_after_commit(tmp_path):
    from io import BytesIO

    root = tmp_path / "private"
    curriculum_dir = root / "curriculos"
    curriculum_dir.mkdir(parents=True)
    old_file = curriculum_dir / "old-curriculum.pdf"
    old_file.write_bytes(b"%PDF-1.4\nold")

    previous_root = ca.app.config["UPLOAD_ROOT"]
    previous_folder = ca.app.config["UPLOAD_FOLDER"]
    ca.app.config["UPLOAD_ROOT"] = str(root)
    ca.app.config["UPLOAD_FOLDER"] = str(curriculum_dir)
    try:
        with ca.app.app_context():
            user = ca.User(
                nome="Professor com currículo",
                email="professor-troca-cv@exemplo.com",
                password_hash=ca.generate_password_hash("Teacher-CV-Replace-2026!"),
            )
            teacher = ca.Teacher(
                nome="Professor com currículo",
                materias="Matemática",
                cidade="Campina Grande",
                disponibilidade="Tarde",
                contato="83999999999",
                status_formacao="cursando",
                aprovado=True,
                curriculo="curriculos/old-curriculum.pdf",
            )
            ca.db.session.add_all([user, teacher])
            ca.db.session.flush()
            ca.db.session.add(ca.TeacherAccount(user_id=user.id, teacher_id=teacher.id))
            teacher_id = teacher.id
            ca.db.session.commit()

        client = ca.app.test_client()
        client.post(
            "/login",
            data={
                "email": "professor-troca-cv@exemplo.com",
                "password": "Teacher-CV-Replace-2026!",
            },
        )
        response = client.post(
            "/professor-profile",
            data={
                "materias": "Matemática",
                "cidade": "Campina Grande",
                "modalidade": "online",
                "preco": "",
                "disponibilidade": "Tarde",
                "descricao": "Aulas de matemática.",
                "contato": "83999999999",
                "status_formacao": "cursando",
                "detalhes_formacao": "Licenciatura em andamento",
                "curriculo": (BytesIO(b"%PDF-1.4\nnew"), "novo.pdf", "application/pdf"),
            },
            content_type="multipart/form-data",
        )
        assert response.status_code == 302
        assert not old_file.exists()
        with ca.app.app_context():
            teacher = ca.db.session.get(ca.Teacher, teacher_id)
            assert teacher.curriculo.startswith("curriculos/")
            new_file = root / teacher.curriculo
            assert new_file.exists()
            assert new_file.read_bytes().startswith(b"%PDF-")
    finally:
        ca.app.config["UPLOAD_ROOT"] = previous_root
        ca.app.config["UPLOAD_FOLDER"] = previous_folder



def test_about_page_has_distinct_project_story_from_homepage():
    client = ca.app.test_client()
    about = client.get("/sobre")
    homepage = client.get("/")

    assert about.status_code == 200
    assert homepage.status_code == 200
    assert "O Conecta Aula começou com uma pergunta".encode("utf-8") in about.data
    assert "O Conecta Aula começou com uma pergunta".encode("utf-8") not in homepage.data
    assert "Estamos na fase de validação".encode("utf-8") in about.data

