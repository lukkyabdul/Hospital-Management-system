import json
from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from database import get_db
import models, schemas
from auth import get_current_user, require_role
import pdf_generator

router = APIRouter(
    prefix="/api/doctor",
    tags=["Doctor"],
    dependencies=[Depends(require_role("doctor"))],
)


def _get_doctor(db: Session, user: models.User) -> models.Doctor:
    doctor = db.query(models.Doctor).filter(models.Doctor.user_id == user.id).first()
    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor profile not found for the current user.",
        )
    return doctor


@router.get("/queue")
def get_queue(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Return today's appointment queue for the authenticated doctor."""
    doctor = _get_doctor(db, current_user)
    today = date.today()
    appointments = (
        db.query(models.Appointment)
        .filter(
            models.Appointment.doctor_id == doctor.id,
            models.Appointment.appointment_date == today,
        )
        .order_by(models.Appointment.token_number.asc())
        .all()
    )

    result = []
    for appt in appointments:
        p = appt.patient
        rx = appt.prescription
        result.append({
            "id": appt.id,
            "appointment_id": appt.id,
            "patient_id": appt.patient_id,
            "name": p.full_name if p else "Patient",
            "patient_name": p.full_name if p else "Patient",
            "age": p.age if p else None,
            "gender": p.gender if p else None,
            "blood_group": p.blood_group if p else None,
            "phone": p.phone if p else None,
            "token_number": appt.token_number,
            "time_slot": appt.time_slot,
            "appointment_date": str(appt.appointment_date),
            "symptoms": appt.symptoms,
            "reason": appt.symptoms,
            "status": appt.status,
            "prescription_id": rx.id if rx else None,
        })
    return result


@router.get("/patient/{patient_id}")
def get_patient(
    patient_id: int,
    appointment_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Return full patient demographics, past visits, and prescriptions."""
    doctor = _get_doctor(db, current_user)
    patient = db.query(models.Patient).filter(models.Patient.id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail=f"Patient with id={patient_id} not found.")

    past_appointments = (
        db.query(models.Appointment)
        .filter(models.Appointment.patient_id == patient_id)
        .order_by(models.Appointment.appointment_date.desc(), models.Appointment.id.desc())
        .all()
    )
    past_prescriptions = (
        db.query(models.Prescription)
        .filter(models.Prescription.patient_id == patient_id)
        .order_by(models.Prescription.created_at.desc())
        .all()
    )

    # Determine active appointment ID for prescribing
    active_appt_id = appointment_id
    active_appt = None
    if active_appt_id:
        active_appt = db.query(models.Appointment).filter(models.Appointment.id == active_appt_id).first()
    if not active_appt:
        active_appt = (
            db.query(models.Appointment)
            .filter(
                models.Appointment.patient_id == patient_id,
                models.Appointment.doctor_id == doctor.id,
                models.Appointment.appointment_date == date.today(),
            )
            .order_by(models.Appointment.id.desc())
            .first()
        )
    if not active_appt and past_appointments:
        active_appt = past_appointments[0]

    history = []
    for rx in past_prescriptions:
        doc_name = rx.doctor.user.full_name if rx.doctor and rx.doctor.user else "Doctor"
        try:
            meds = json.loads(rx.medicines_json) if rx.medicines_json else []
            meds_str = ", ".join(
                f"{m.get('name', '')} ({m.get('dosage', '')})" for m in meds if isinstance(m, dict)
            )
        except Exception:
            meds_str = rx.medicines_json or ""
        history.append({
            "prescription_id": rx.id,
            "date": rx.created_at.isoformat() if rx.created_at else None,
            "diagnosis": rx.diagnosis,
            "prescription": meds_str,
            "lab_tests": rx.lab_tests_recommended,
            "doctor": doc_name,
        })

    return {
        "patient_id": patient.id,
        "name": patient.full_name,
        "full_name": patient.full_name,
        "age": patient.age,
        "gender": patient.gender,
        "blood_group": patient.blood_group,
        "phone": patient.phone,
        "allergies": patient.allergies,
        "medical_history": patient.medical_history,
        "appointment_id": active_appt.id if active_appt else None,
        "token_number": active_appt.token_number if active_appt else None,
        "status": active_appt.status if active_appt else None,
        "symptoms": active_appt.symptoms if active_appt else None,
        "reason": active_appt.symptoms if active_appt else None,
        "history": history,
    }


@router.post("/prescription", status_code=status.HTTP_201_CREATED)
def create_prescription(
    payload: schemas.PrescriptionCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Create a prescription and auto-complete the linked appointment."""
    doctor = _get_doctor(db, current_user)
    appointment = (
        db.query(models.Appointment)
        .filter(models.Appointment.id == payload.appointment_id)
        .first()
    )
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found.")

    if appointment.doctor_id != doctor.id:
        raise HTTPException(status_code=403, detail="Not authorised to prescribe for this appointment.")

    existing = (
        db.query(models.Prescription)
        .filter(models.Prescription.appointment_id == payload.appointment_id)
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="A prescription already exists for this appointment.")

    meds_json = payload.medicines_json
    if not meds_json and payload.medicines is not None:
        meds_json = json.dumps(payload.medicines)

    new_rx = models.Prescription(
        appointment_id=appointment.id,
        doctor_id=doctor.id,
        patient_id=appointment.patient_id,
        diagnosis=payload.diagnosis,
        medicines_json=meds_json or "[]",
        lab_tests_recommended=payload.lab_tests_recommended,
        follow_up_date=payload.follow_up_date,
        notes=payload.notes,
    )
    db.add(new_rx)
    appointment.status = "Completed"
    db.add(models.AuditLog(
        user_id=current_user.id,
        action=f"Issued e-prescription for Appointment #{appointment.id}",
        timestamp=datetime.utcnow(),
    ))
    db.commit()
    db.refresh(new_rx)

    return {
        "id": new_rx.id,
        "prescription_id": new_rx.id,
        "appointment_id": new_rx.appointment_id,
        "doctor_id": new_rx.doctor_id,
        "patient_id": new_rx.patient_id,
        "diagnosis": new_rx.diagnosis,
        "medicines_json": new_rx.medicines_json,
        "lab_tests_recommended": new_rx.lab_tests_recommended,
        "follow_up_date": new_rx.follow_up_date,
        "notes": new_rx.notes,
        "created_at": new_rx.created_at,
    }


@router.get("/prescription/{appointment_id}", response_model=schemas.PrescriptionResponse)
def get_prescription(appointment_id: int, db: Session = Depends(get_db)):
    rx = (
        db.query(models.Prescription)
        .filter(models.Prescription.appointment_id == appointment_id)
        .first()
    )
    if not rx:
        raise HTTPException(status_code=404, detail="No prescription found for this appointment.")
    return rx


@router.get("/prescription/{prescription_id}/pdf")
def download_prescription_pdf(prescription_id: int, db: Session = Depends(get_db)):
    rx = db.query(models.Prescription).filter(models.Prescription.id == prescription_id).first()
    if not rx:
        raise HTTPException(status_code=404, detail="Prescription not found.")

    patient = rx.patient
    doctor = rx.doctor
    doc_user = doctor.user if doctor else None
    dept = doctor.department if doctor else None

    try:
        medicines = json.loads(rx.medicines_json) if rx.medicines_json else []
    except Exception:
        medicines = []

    lab_tests = []
    if rx.lab_tests_recommended:
        lab_tests = [t.strip() for t in rx.lab_tests_recommended.split(",") if t.strip()]

    pdf_bytes = pdf_generator.generate_prescription_pdf({
        "rx_number": f"RX-{rx.id:05d}",
        "prescription_date": rx.created_at.strftime("%d-%b-%Y") if rx.created_at else date.today().strftime("%d-%b-%Y"),
        "patient_name": patient.full_name if patient else "N/A",
        "patient_id": f"P-{patient.id:04d}" if patient else "N/A",
        "age": str(patient.age) if patient and patient.age else "N/A",
        "gender": patient.gender if patient and patient.gender else "N/A",
        "blood_group": patient.blood_group if patient and patient.blood_group else "N/A",
        "contact": patient.phone if patient and patient.phone else "N/A",
        "doctor_name": doc_user.full_name if doc_user else "N/A",
        "doctor_qualification": doctor.qualification if doctor else "N/A",
        "doctor_reg_no": f"HMS-DOC-{doctor.id:03d}" if doctor else "N/A",
        "department": dept.name if dept else "N/A",
        "diagnosis": rx.diagnosis or "N/A",
        "medicines": medicines,
        "lab_tests": lab_tests,
        "notes": rx.notes or "",
        "follow_up_date": rx.follow_up_date.strftime("%d-%b-%Y") if rx.follow_up_date else "As advised",
    })

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="prescription_{prescription_id}.pdf"'},
    )


@router.get("/my-profile")
def get_my_profile(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    doctor = _get_doctor(db, current_user)
    return {
        "doctor_id": doctor.id,
        "full_name": current_user.full_name,
        "email": current_user.email,
        "phone": current_user.phone,
        "specialization": doctor.specialization,
        "qualification": doctor.qualification,
        "available_days": doctor.available_days,
        "slot_duration_mins": doctor.slot_duration_mins,
        "is_available": doctor.is_available,
        "department": doctor.department.name if doctor.department else None,
        "base_consultation_fee": doctor.department.base_consultation_fee if doctor.department else 0.0,
    }
