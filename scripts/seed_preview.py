import os
import sys
from datetime import date, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

if os.environ.get("CONECTA_PREVIEW") != "1":
    raise SystemExit(
        "Este script só pode ser executado no ambiente local de prévia "
        "(CONECTA_PREVIEW=1)."
    )

from werkzeug.security import generate_password_hash

from app import (
    Application,
    Institution,
    Opportunity,
    Teacher,
    TeacherAccount,
    User,
    app,
    db,
)


def password_hash(value):
    return generate_password_hash(value, method="pbkdf2:sha256")


with app.app_context():
    institution_email = "escola@demo.conectaaula.local"
    institution = Institution.query.filter_by(email=institution_email).first()
    if not institution:
        institution = Institution(
            name="Escola Demonstração",
            email=institution_email,
            phone="(83) 3333-2026",
            city="Campina Grande",
            state="PB",
            password_hash=password_hash("Escola-Demo-2026!"),
            is_active=True,
            is_verified=True,
        )
        db.session.add(institution)
        db.session.flush()

    teacher_email = "professor@demo.conectaaula.local"
    teacher_user = User.query.filter_by(email=teacher_email).first()
    teacher = None
    if teacher_user:
        account = TeacherAccount.query.filter_by(user_id=teacher_user.id).first()
        teacher = Teacher.query.get(account.teacher_id) if account else None

    if not teacher:
        teacher_user = User(
            nome="Ana Professora Demonstração",
            email=teacher_email,
            password_hash=password_hash("Professor-Demo-2026!"),
            cidade="Campina Grande",
            bio="Professora demonstrativa para explorar o fluxo de candidaturas.",
        )
        teacher = Teacher(
            nome="Ana Professora Demonstração",
            materias="Matemática",
            cidade="Campina Grande",
            modalidade="presencial e online",
            preco="A combinar",
            disponibilidade="Manhã e tarde",
            descricao="Licenciada em Matemática, com experiência nos anos finais do Ensino Fundamental.",
            contato="(83) 99999-2026",
            aprovado=True,
            status_formacao="formado",
            detalhes_formacao="Licenciatura em Matemática",
        )
        db.session.add_all([teacher_user, teacher])
        db.session.flush()
        db.session.add(
            TeacherAccount(user_id=teacher_user.id, teacher_id=teacher.id)
        )

    db.session.flush()

    opportunity = Opportunity.query.filter_by(
        institution_id=institution.id,
        title="Professor(a) substituto(a) de Matemática",
    ).first()
    if not opportunity:
        opportunity = Opportunity(
            institution_id=institution.id,
            title="Professor(a) substituto(a) de Matemática",
            subject="Matemática",
            description=(
                "Oportunidade demonstrativa para conhecer a experiência do Conecta Gestão. "
                "A escola precisa de uma substituição temporária para turmas do Ensino Fundamental II. "
                "É importante ter licenciatura na área e disponibilidade no turno da manhã."
            ),
            city="Campina Grande",
            state="PB",
            modality="presencial",
            start_date=date.today() + timedelta(days=14),
            start_time=time(7, 0),
            end_time=time(11, 30),
            remuneration=180.00,
            status="open",
        )
        db.session.add(opportunity)
        db.session.flush()

    existing_application = Application.query.filter_by(
        opportunity_id=opportunity.id,
        teacher_id=teacher.id,
    ).first()
    if not existing_application:
        db.session.add(
            Application(
                opportunity_id=opportunity.id,
                teacher_id=teacher.id,
                applicant_user_id=teacher_user.id,
                cover_letter=(
                    "Tenho licenciatura em Matemática e disponibilidade para "
                    "assumir a substituição. Esta é uma candidatura demonstrativa."
                ),
                status="pending",
            )
        )

    db.session.commit()

print("Dados demonstrativos preparados com sucesso.")
print("Instituição: escola@demo.conectaaula / Escola-Demo-2026!")
print("Professora: professor@demo.conectaaula / Professor-Demo-2026!")
print("Admin: admin@conectaaula.local / Conecta-Preview-2026!")
