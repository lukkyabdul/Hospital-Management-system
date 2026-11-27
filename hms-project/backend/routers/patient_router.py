import json
from datetime import date, datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from database import get_db
import models, schemas
from auth import require_role
import pdf_generator

router = APIRouter(
    prefix="/api/patient",
    tags=["Patient"],
)


def _get_patient(db: Session, current_user: models.User) -> models.Patient:
    patient = db.query(models.Patient).filter(models.Patient.user_id == current_user.id).first()
    if not patient:
        patient = models.Patient(
            user_id=current_user.id,
            full_name=current_user.full_name,
            phone=current_user.phone,
        )
        db.add(patient)
        db.commit()
        db.refresh(patient)
    return patient


@router.get("/profile")
def get_profile(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("patient")),
):
    patient = _get_patient(db, current_user)
    return {
        "id": patient.id,
        "user_id": patient.user_id,
        "full_name": patient.full_name,
        "email": current_user.email,
        "age": patient.age,
        "gender": patient.gender,
        "blood_group": patient.blood_group,
        "phone": patient.phone or current_user.phone,
        "allergies": patient.allergies,
        "medical_history": patient.medical_history,
    }


@router.put("/profile")
def update_profile(
    payload: schemas.PatientProfileUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("patient")),
):
    patient = _get_patient(db, current_user)
    for field in ("full_name", "age", "gender", "blood_group", "phone", "allergies", "medical_history"):
        val = getattr(payload, field, None)
        if val is not None:
            setattr(patient, field, val)
    if payload.full_name:
        current_user.full_name = payload.full_name
    if payload.phone:
        current_user.phone = payload.phone
    db.commit()
    db.refresh(patient)
    return {
        "message": "Profile updated successfully.",
        "full_name": patient.full_name,
        "age": patient.age,
        "gender": patient.gender,
        "blood_group": patient.blood_group,
        "phone": patient.phone,
        "allergies": patient.allergies,
        "medical_history": patient.medical_history,
    }


@router.get("/appointments")
def list_appointments(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("patient")),
):
    patient = _get_patient(db, current_user)
    appts = (
        db.query(models.Appointment)
        .filter(models.Appointment.patient_id == patient.id)
        .order_by(models.Appointment.appointment_date.desc(), models.Appointment.id.desc())
        .all()
    )

    result = []
    for appt in appts:
        doc = appt.doctor
        doc_name = doc.user.full_name if doc and doc.user else "Doctor"
        dept_name = doc.department.name if doc and doc.department else "General Medicine"
        slot_mins = (doc.slot_duration_mins if doc else 15) or 15

        tokens_ahead = 0
        if appt.status in ("Waiting", "In-Consultation"):
            tokens_ahead = (
                db.query(models.Appointment)
                .filter(
                    models.Appointment.doctor_id == appt.doctor_id,
                    models.Appointment.appointment_date == appt.appointment_date,
                    models.Appointment.token_number < appt.token_number,
                    models.Appointment.status.in_(["Waiting", "In-Consultation"]),
                )
                .count()
            )
        est_wait = tokens_ahead * slot_mins

        result.append({
            "id": appt.id,
            "appointment_id": appt.id,
            "appointment_date": str(appt.appointment_date),
            "time_slot": appt.time_slot,
            "token_number": appt.token_number,
            "symptoms": appt.symptoms,
            "status": appt.status,
            "doctor_name": doc_name,
            "department": dept_name,
            "estimated_wait": est_wait,
            "estimated_wait_minutes": est_wait,
        })
    return result


@router.post("/appointment", status_code=status.HTTP_201_CREATED)
def book_appointment(
    payload: schemas.AppointmentCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("patient")),
):
    patient = _get_patient(db, current_user)
    doctor = db.query(models.Doctor).filter(models.Doctor.id == payload.doctor_id).first()
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found.")

    appt_date = payload.appointment_date
    existing_count = (
        db.query(models.Appointment)
        .filter(
            models.Appointment.doctor_id == doctor.id,
            models.Appointment.appointment_date == appt_date,
            models.Appointment.status != "Cancelled",
        )
        .count()
    )
    active_ahead = (
        db.query(models.Appointment)
        .filter(
            models.Appointment.doctor_id == doctor.id,
            models.Appointment.appointment_date == appt_date,
            models.Appointment.status.in_(["Waiting", "In-Consultation"]),
        )
        .count()
    )
    token_number = existing_count + 1
    slot_duration = doctor.slot_duration_mins or 15
    estimated_wait = active_ahead * slot_duration

    new_appt = models.Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        appointment_date=appt_date,
        time_slot=payload.time_slot,
        token_number=token_number,
        symptoms=payload.symptoms,
        status="Waiting",
    )
    db.add(new_appt)
    db.flush()
    db.add(models.AuditLog(
        user_id=current_user.id,
        action=f"Patient booked appointment #{new_appt.id} (Token #{token_number})",
        timestamp=datetime.utcnow(),
    ))
    db.commit()
    db.refresh(new_appt)

    return {
        "message": "Appointment booked successfully.",
        "id": new_appt.id,
        "appointment_id": new_appt.id,
        "token_number": token_number,
        "estimated_wait": estimated_wait,
        "estimated_wait_minutes": estimated_wait,
        "appointment_date": str(appt_date),
        "time_slot": new_appt.time_slot,
        "doctor_id": doctor.id,
        "doctor_name": doctor.user.full_name if doctor.user else "Doctor",
        "department_name": doctor.department.name if doctor.department else "General Medicine",
        "status": new_appt.status,
    }


@router.patch("/appointment/{appointment_id}/cancel")
def cancel_my_appointment(
    appointment_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("patient")),
):
    patient = _get_patient(db, current_user)
    appt = (
        db.query(models.Appointment)
        .filter(
            models.Appointment.id == appointment_id,
            models.Appointment.patient_id == patient.id,
        )
        .first()
    )
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    if appt.status in ("Completed", "Cancelled"):
        raise HTTPException(status_code=400, detail=f"Cannot cancel '{appt.status}' appointment.")
    appt.status = "Cancelled"
    db.commit()
    return {"message": "Appointment cancelled.", "status": appt.status}


@router.get("/appointment/{appointment_id}/estimated-wait")
def get_estimated_wait(
    appointment_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("patient")),
):
    patient = _get_patient(db, current_user)
    appt = (
        db.query(models.Appointment)
        .filter(
            models.Appointment.id == appointment_id,
            models.Appointment.patient_id == patient.id,
        )
        .first()
    )
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    if appt.status == "Cancelled":
        raise HTTPException(status_code=400, detail="Appointment is cancelled.")

    doctor = appt.doctor
    slot_duration = (doctor.slot_duration_mins if doctor else 15) or 15
    tokens_ahead = (
        db.query(models.Appointment)
        .filter(
            models.Appointment.doctor_id == appt.doctor_id,
            models.Appointment.appointment_date == appt.appointment_date,
            models.Appointment.token_number < appt.token_number,
            models.Appointment.status.in_(["Waiting", "In-Consultation"]),
        )
        .count()
    )
    estimated_wait = tokens_ahead * slot_duration

    return {
        "appointment_id": appt.id,
        "token_number": appt.token_number,
        "position_in_queue": tokens_ahead + 1,
        "estimated_wait": estimated_wait,
        "estimated_wait_minutes": estimated_wait,
        "appointment_date": str(appt.appointment_date),
        "status": appt.status,
    }


@router.get("/prescriptions")
def list_prescriptions(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("patient")),
):
    patient = _get_patient(db, current_user)
    rxs = (
        db.query(models.Prescription)
        .filter(models.Prescription.patient_id == patient.id)
        .order_by(models.Prescription.created_at.desc())
        .all()
    )
    result = []
    for rx in rxs:
        doc_name = rx.doctor.user.full_name if rx.doctor and rx.doctor.user else "Doctor"
        try:
            meds = json.loads(rx.medicines_json) if rx.medicines_json else []
        except Exception:
            meds = []
        result.append({
            "id": rx.id,
            "prescription_id": rx.id,
            "doctor_name": doc_name,
            "appointment_id": rx.appointment_id,
            "diagnosis": rx.diagnosis,
            "medications": meds,
            "medicines": meds,
            "lab_tests_recommended": rx.lab_tests_recommended,
            "follow_up_date": str(rx.follow_up_date) if rx.follow_up_date else None,
            "notes": rx.notes,
            "created_at": rx.created_at,
        })
    return result


@router.get("/prescription/{prescription_id}/pdf")
def download_prescription_pdf(
    prescription_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("patient")),
):
    patient = _get_patient(db, current_user)
    rx = (
        db.query(models.Prescription)
        .filter(
            models.Prescription.id == prescription_id,
            models.Prescription.patient_id == patient.id,
        )
        .first()
    )
    if not rx:
        raise HTTPException(status_code=404, detail="Prescription not found.")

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
        "patient_name": patient.full_name,
        "patient_id": f"P-{patient.id:04d}",
        "age": str(patient.age) if patient.age else "N/A",
        "gender": patient.gender or "N/A",
        "blood_group": patient.blood_group or "N/A",
        "contact": patient.phone or "N/A",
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
        headers={"Content-Disposition": f'attachment; filename="prescription_{rx.id}.pdf"'},
    )


@router.get("/bills")
def list_bills(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("patient")),
):
    patient = _get_patient(db, current_user)
    bills = (
        db.query(models.Bill)
        .filter(models.Bill.patient_id == patient.id)
        .order_by(models.Bill.created_at.desc())
        .all()
    )
    result = []
    for bill in bills:
        paid = bill.total_amount if bill.payment_status == "Paid" else 0.0
        result.append({
            "id": bill.id,
            "bill_id": bill.id,
            "appointment_id": bill.appointment_id,
            "consultation_fee": bill.consultation_fee,
            "lab_charges": bill.lab_charges,
            "room_or_misc_charges": bill.room_or_misc_charges,
            "gst_amount": bill.gst_amount,
            "total_amount": bill.total_amount,
            "paid_amount": paid,
            "due_amount": round(bill.total_amount - paid, 2),
            "payment_status": bill.payment_status,
            "status": bill.payment_status,
            "payment_mode": bill.payment_mode,
            "created_at": bill.created_at,
            "items": [
                {"description": "Consultation Fee", "amount": bill.consultation_fee},
                {"description": "Lab Charges", "amount": bill.lab_charges},
                {"description": "Room / Misc Charges", "amount": bill.room_or_misc_charges},
                {"description": "GST (18%)", "amount": bill.gst_amount},
            ],
        })
    return result


@router.get("/bill/{bill_id}/pdf")
def download_bill_pdf(
    bill_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("patient")),
):
    patient = _get_patient(db, current_user)
    bill = (
        db.query(models.Bill)
        .filter(models.Bill.id == bill_id, models.Bill.patient_id == patient.id)
        .first()
    )
    if not bill:
        raise HTTPException(status_code=404, detail="Bill not found.")

    appt = bill.appointment
    doctor = appt.doctor if appt else None
    dept = doctor.department if doctor else None

    pdf_bytes = pdf_generator.generate_bill_pdf({
        "bill_number": f"BL-{bill.id:05d}",
        "bill_date": bill.created_at.strftime("%d-%b-%Y") if bill.created_at else date.today().strftime("%d-%b-%Y"),
        "patient_name": patient.full_name,
        "patient_id": f"P-{patient.id:04d}",
        "age": str(patient.age) if patient.age else "N/A",
        "gender": patient.gender or "N/A",
        "ward": "Out-Patient (OP)",
        "appointment_date": str(appt.appointment_date) if appt else "N/A",
        "doctor_name": doctor.user.full_name if doctor and doctor.user else "N/A",
        "department": dept.name if dept else "N/A",
        "consultation_fee": bill.consultation_fee,
        "lab_charges": bill.lab_charges,
        "misc_charges": bill.room_or_misc_charges,
        "payment_mode": bill.payment_mode or "Cash",
        "payment_status": bill.payment_status or "Paid",
    })

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="bill_{bill.id}.pdf"'},
    )


@router.get("/departments")
def list_departments(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("patient")),
):
    depts = db.query(models.Department).order_by(models.Department.name.asc()).all()
    return [
        {
            "id": d.id,
            "name": d.name,
            "description": d.description,
            "base_consultation_fee": d.base_consultation_fee,
        }
        for d in depts
    ]


@router.get("/doctors")
def list_doctors(
    department_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("patient")),
):
    query = db.query(models.Doctor).filter(models.Doctor.is_available == True)
    if department_id is not None:
        query = query.filter(models.Doctor.department_id == department_id)
    doctors = query.all()
    return [
        {
            "id": d.id,
            "name": d.user.full_name if d.user else "Doctor",
            "full_name": d.user.full_name if d.user else "Doctor",
            "specialization": d.specialization,
            "qualification": d.qualification,
            "department_id": d.department_id,
            "department": d.department.name if d.department else None,
            "consultation_fee": d.department.base_consultation_fee if d.department else 500.0,
            "slot_duration_mins": d.slot_duration_mins,
            "available_days": d.available_days,
        }
        for d in doctors
    ]
