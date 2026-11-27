from datetime import date, datetime
from typing import Optional
from sqlalchemy.orm import Session

from auth import get_password_hash
from database import SessionLocal
from models import (
    User,
    Department,
    Doctor,
    Patient,
    Appointment,
    AuditLog,
)


def ensure_demo_aliases(db: Session):
    """Ensure 1-click demo emails on index.html exist alongside seeded staff/patient records."""
    # 1. doctor@hms.com -> linked to Cardiology department
    if not db.query(User).filter(User.email == "doctor@hms.com").first():
        cardio = db.query(Department).filter(Department.name == "Cardiology").first()
        if cardio:
            doc_user = User(
                full_name="Dr. Arjun Sharma",
                email="doctor@hms.com",
                password_hash=get_password_hash("Doctor@123"),
                role="doctor",
                phone="9000000109",
            )
            db.add(doc_user)
            db.flush()
            db.add(Doctor(
                user_id=doc_user.id,
                department_id=cardio.id,
                specialization="Cardiologist",
                qualification="MBBS, MD (Cardiology)",
                available_days="Mon,Tue,Wed,Thu,Fri,Sat",
                slot_duration_mins=15,
                is_available=True,
            ))

    # 2. reception@hms.com / Recep@123
    if not db.query(User).filter(User.email == "reception@hms.com").first():
        db.add(User(
            full_name="Front Desk Receptionist",
            email="reception@hms.com",
            password_hash=get_password_hash("Recep@123"),
            role="receptionist",
            phone="9000000209",
        ))

    # 3. patient@hms.com / Patient@123
    if not db.query(User).filter(User.email == "patient@hms.com").first():
        pat_user = User(
            full_name="Demo Patient",
            email="patient@hms.com",
            password_hash=get_password_hash("Patient@123"),
            role="patient",
            phone="9000000309",
        )
        db.add(pat_user)
        db.flush()
        db.add(Patient(
            user_id=pat_user.id,
            full_name="Demo Patient",
            age=32,
            gender="Male",
            blood_group="O+",
            phone="9000000309",
            allergies="None",
            medical_history="Routine health checkup",
        ))
    db.commit()


def seed_database(db: Optional[Session] = None):
    """Idempotently seed departments, admin, 4 doctors, 2 receptionists, 3 patients, and 2 appointments."""
    own_session = db is None
    if own_session:
        db = SessionLocal()

    try:
        existing_admin = db.query(User).filter(User.email == "admin@hms.com").first()
        if existing_admin:
            ensure_demo_aliases(db)
            print("[seed] Database already seeded — skipping.")
            return

        print("[seed] Seeding database ...")

        # 1. Departments
        dept_data = [
            ("Cardiology", "Heart and cardiovascular system care", 800.0),
            ("Orthopedics", "Bone, joint, and musculoskeletal care", 600.0),
            ("Pediatrics", "Infant, child, and adolescent healthcare", 500.0),
            ("General Medicine", "Primary care and internal medicine", 400.0),
            ("Neurology", "Brain, spinal cord, and nervous system care", 900.0),
            ("Dermatology", "Skin, hair, and nail treatments", 550.0),
        ]

        departments: dict[str, Department] = {}
        for name, desc, fee in dept_data:
            dept = Department(name=name, description=desc, base_consultation_fee=fee)
            db.add(dept)
            departments[name] = dept
        db.flush()

        # 2. Admin user
        admin_user = User(
            full_name="System Administrator",
            email="admin@hms.com",
            password_hash=get_password_hash("Admin@123"),
            role="admin",
            phone="9000000001",
        )
        db.add(admin_user)
        db.flush()

        # 3. 4 Doctor users + profiles
        doctor_data = [
            {
                "full_name": "Dr. Arjun Sharma",
                "email": "arjun.sharma@hms.com",
                "phone": "9000000101",
                "specialization": "Cardiologist",
                "qualification": "MBBS, MD (Cardiology)",
                "department": "Cardiology",
                "available_days": "Mon,Tue,Wed,Thu,Fri,Sat",
            },
            {
                "full_name": "Dr. Priya Nair",
                "email": "priya.nair@hms.com",
                "phone": "9000000102",
                "specialization": "Orthopedic Surgeon",
                "qualification": "MBBS, MS (Orthopedics)",
                "department": "Orthopedics",
                "available_days": "Mon,Tue,Wed,Thu,Fri",
            },
            {
                "full_name": "Dr. Rohit Verma",
                "email": "rohit.verma@hms.com",
                "phone": "9000000103",
                "specialization": "Pediatrician",
                "qualification": "MBBS, MD (Pediatrics)",
                "department": "Pediatrics",
                "available_days": "Mon,Tue,Wed,Thu,Fri,Sat",
            },
            {
                "full_name": "Dr. Sneha Kapoor",
                "email": "sneha.kapoor@hms.com",
                "phone": "9000000104",
                "specialization": "Neurologist",
                "qualification": "MBBS, DM (Neurology)",
                "department": "Neurology",
                "available_days": "Mon,Wed,Fri,Sat",
            },
        ]

        doctors: dict[str, Doctor] = {}
        for d in doctor_data:
            user = User(
                full_name=d["full_name"],
                email=d["email"],
                password_hash=get_password_hash("Doctor@123"),
                role="doctor",
                phone=d["phone"],
            )
            db.add(user)
            db.flush()

            doc = Doctor(
                user_id=user.id,
                department_id=departments[d["department"]].id,
                specialization=d["specialization"],
                qualification=d["qualification"],
                available_days=d["available_days"],
                slot_duration_mins=15,
                is_available=True,
            )
            db.add(doc)
            doctors[d["full_name"]] = doc
        db.flush()

        # 4. 2 Receptionist users
        for idx, (name, email, phone) in enumerate([
            ("Receptionist One", "recept@hms.com", "9000000201"),
            ("Receptionist Two", "recept2@hms.com", "9000000202"),
        ], start=1):
            db.add(User(
                full_name=name,
                email=email,
                password_hash=get_password_hash("Recept@123"),
                role="receptionist",
                phone=phone,
            ))
        db.flush()

        # 5. 3 Sample patients
        patient_data = [
            {
                "full_name": "Ravi Kumar",
                "email": "ravi.kumar@example.com",
                "age": 34,
                "gender": "Male",
                "blood_group": "O+",
                "phone": "9876543210",
                "allergies": "Penicillin",
                "medical_history": "Mild hypertension",
            },
            {
                "full_name": "Anjali Singh",
                "email": "anjali.singh@example.com",
                "age": 39,
                "gender": "Female",
                "blood_group": "B+",
                "phone": "9123456780",
                "allergies": "None",
                "medical_history": "History of migraines",
            },
            {
                "full_name": "Mohan Das",
                "email": "mohan.das@example.com",
                "age": 52,
                "gender": "Male",
                "blood_group": "A-",
                "phone": "9988776655",
                "allergies": "Sulfa drugs",
                "medical_history": "Type 2 Diabetes",
            },
        ]

        sample_patients: list[Patient] = []
        for p in patient_data:
            user = User(
                full_name=p["full_name"],
                email=p["email"],
                password_hash=get_password_hash("Patient@123"),
                role="patient",
                phone=p["phone"],
            )
            db.add(user)
            db.flush()

            patient = Patient(
                user_id=user.id,
                full_name=p["full_name"],
                age=p["age"],
                gender=p["gender"],
                blood_group=p["blood_group"],
                phone=p["phone"],
                allergies=p["allergies"],
                medical_history=p["medical_history"],
            )
            db.add(patient)
            sample_patients.append(patient)
        db.flush()

        # 6. 2 Sample appointments for today
        today = date.today()
        db.add(Appointment(
            patient_id=sample_patients[0].id,
            doctor_id=doctors["Dr. Arjun Sharma"].id,
            appointment_date=today,
            time_slot="10:00 AM",
            token_number=1,
            symptoms="Chest pain and shortness of breath",
            status="In-Consultation",
        ))
        db.add(Appointment(
            patient_id=sample_patients[1].id,
            doctor_id=doctors["Dr. Sneha Kapoor"].id,
            appointment_date=today,
            time_slot="11:30 AM",
            token_number=1,
            symptoms="Severe headache and dizziness",
            status="Waiting",
        ))

        db.add(AuditLog(
            user_id=admin_user.id,
            action="System initialized and default seed data created",
            timestamp=datetime.utcnow(),
        ))

        db.commit()
        ensure_demo_aliases(db)
        print("[seed] Database seeding complete.")
    finally:
        if own_session:
            db.close()
