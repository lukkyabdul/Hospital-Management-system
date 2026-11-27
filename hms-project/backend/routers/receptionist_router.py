from datetime import date, datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from database import get_db
import models, schemas
from auth import get_current_user, require_role
import pdf_generator

router = APIRouter(
    prefix="/api/receptionist",
    tags=["Receptionist"],
    dependencies=[Depends(require_role("receptionist"))],
)


@router.post("/register-patient", status_code=status.HTTP_201_CREATED)
def register_patient(
    payload: schemas.PatientCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Register a walk-in patient (no user_id required)."""
    if payload.phone:
        existing = db.query(models.Patient).filter(models.Patient.phone == payload.phone).first()
        if existing:
            raise HTTPException(
                status_code=409,
                detail=f"Patient with phone {payload.phone} already exists (ID: {existing.id}).",
            )

    patient = models.Patient(
        user_id=None,
        full_name=payload.full_name,
        age=payload.age,
        gender=payload.gender,
        blood_group=payload.blood_group,
        phone=payload.phone,
        allergies=payload.allergies,
        medical_history=payload.medical_history,
    )
    db.add(patient)
    db.flush()
    db.add(models.AuditLog(
        user_id=current_user.id,
        action=f"Registered walk-in patient: {patient.full_name} (ID: {patient.id})",
        timestamp=datetime.utcnow(),
    ))
    db.commit()
    db.refresh(patient)

    return {
        "id": patient.id,
        "patient_id": patient.id,
        "full_name": patient.full_name,
        "age": patient.age,
        "gender": patient.gender,
        "blood_group": patient.blood_group,
        "phone": patient.phone,
        "message": "Patient registered successfully.",
    }


@router.get("/patients")
def search_patients(
    q: Optional[str] = None,
    name: Optional[str] = None,
    phone: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Search patients by query string, name, or phone."""
    query = db.query(models.Patient)
    if q:
        query = query.filter(
            (models.Patient.full_name.ilike(f"%{q}%"))
            | (models.Patient.phone.ilike(f"%{q}%"))
        )
    elif name or phone:
        if name:
            query = query.filter(models.Patient.full_name.ilike(f"%{name}%"))
        if phone:
            query = query.filter(models.Patient.phone.ilike(f"%{phone}%"))
    else:
        return query.order_by(models.Patient.id.desc()).limit(25).all()

    return query.order_by(models.Patient.id.desc()).all()


@router.post("/appointment", status_code=status.HTTP_201_CREATED)
def book_appointment(
    payload: schemas.AppointmentCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Book appointment and auto-generate OP token number for today/date."""
    patient = db.query(models.Patient).filter(models.Patient.id == payload.patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")

    doctor = db.query(models.Doctor).filter(models.Doctor.id == payload.doctor_id).first()
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found.")

    appt_date = payload.appointment_date or date.today()
    existing_count = (
        db.query(models.Appointment)
        .filter(
            models.Appointment.doctor_id == doctor.id,
            models.Appointment.appointment_date == appt_date,
            models.Appointment.status != "Cancelled",
        )
        .count()
    )
    token_number = existing_count + 1

    appointment = models.Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        appointment_date=appt_date,
        time_slot=payload.time_slot,
        token_number=token_number,
        symptoms=payload.symptoms,
        status="Waiting",
    )
    db.add(appointment)
    db.flush()
    db.add(models.AuditLog(
        user_id=current_user.id,
        action=f"Booked OP Appointment #{appointment.id} (Token #{token_number}) for {patient.full_name}",
        timestamp=datetime.utcnow(),
    ))
    db.commit()
    db.refresh(appointment)

    doc_name = doctor.user.full_name if doctor.user else "Doctor"
    return {
        "id": appointment.id,
        "appointment_id": appointment.id,
        "token_number": token_number,
        "patient_name": patient.full_name,
        "doctor_name": doc_name,
        "appointment_date": str(appt_date),
        "time_slot": appointment.time_slot,
        "status": appointment.status,
        "message": "Appointment booked successfully.",
    }


@router.get("/queue")
def get_queue(
    doctor_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Return today's OP queue, optionally filtered by doctor_id or status."""
    today = date.today()
    query = db.query(models.Appointment).filter(models.Appointment.appointment_date == today)
    if doctor_id:
        query = query.filter(models.Appointment.doctor_id == doctor_id)
    if status_filter:
        query = query.filter(models.Appointment.status == status_filter)

    appointments = query.order_by(models.Appointment.token_number.asc()).all()
    result = []
    for appt in appointments:
        p = appt.patient
        d = appt.doctor
        dept = d.department if d else None
        result.append({
            "id": appt.id,
            "appointment_id": appt.id,
            "token_number": appt.token_number,
            "patient_id": appt.patient_id,
            "patient_name": p.full_name if p else "Patient",
            "patient_phone": p.phone if p else None,
            "doctor_id": appt.doctor_id,
            "doctor_name": d.user.full_name if d and d.user else "Doctor",
            "department": dept.name if dept else "General Medicine",
            "consultation_fee": dept.base_consultation_fee if dept else 500.0,
            "symptoms": appt.symptoms,
            "time_slot": appt.time_slot,
            "appointment_date": str(appt.appointment_date),
            "status": appt.status,
            "has_bill": appt.bill is not None,
        })
    return result


@router.put("/queue/{appointment_id}/call-next")
def call_next(appointment_id: int, db: Session = Depends(get_db)):
    appt = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    if appt.status != "Waiting":
        raise HTTPException(status_code=400, detail=f"Cannot call appointment with status '{appt.status}'.")
    appt.status = "In-Consultation"
    db.commit()
    return {"appointment_id": appt.id, "status": appt.status}


@router.put("/queue/{appointment_id}/complete")
def complete_appointment(appointment_id: int, db: Session = Depends(get_db)):
    appt = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    if appt.status not in ("Waiting", "In-Consultation"):
        raise HTTPException(status_code=400, detail=f"Cannot complete appointment with status '{appt.status}'.")
    appt.status = "Completed"
    db.commit()
    return {"appointment_id": appt.id, "status": appt.status}


@router.put("/queue/{appointment_id}/cancel")
def cancel_appointment(appointment_id: int, db: Session = Depends(get_db)):
    appt = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    if appt.status in ("Completed", "Cancelled"):
        raise HTTPException(status_code=400, detail=f"Appointment is already '{appt.status}'.")
    appt.status = "Cancelled"
    db.commit()
    return {"appointment_id": appt.id, "status": appt.status}


@router.get("/billing")
def list_pending_billing(db: Session = Depends(get_db)):
    """Return completed appointments that do not yet have a generated bill."""
    completed_appts = (
        db.query(models.Appointment)
        .filter(models.Appointment.status == "Completed")
        .order_by(models.Appointment.id.desc())
        .all()
    )
    result = []
    for appt in completed_appts:
        if appt.bill is not None:
            continue
        p = appt.patient
        d = appt.doctor
        dept = d.department if d else None
        result.append({
            "appointment_id": appt.id,
            "token_number": appt.token_number,
            "patient_id": appt.patient_id,
            "patient_name": p.full_name if p else "Patient",
            "doctor_name": d.user.full_name if d and d.user else "Doctor",
            "department": dept.name if dept else "General Medicine",
            "consultation_fee": dept.base_consultation_fee if dept else 500.0,
            "appointment_date": str(appt.appointment_date),
            "time_slot": appt.time_slot,
            "symptoms": appt.symptoms,
        })
    return result


@router.get("/billing/today-summary")
def today_billing_summary(db: Session = Depends(get_db)):
    today = date.today()
    total = (
        db.query(func.sum(models.Bill.total_amount))
        .filter(func.date(models.Bill.created_at) == today, models.Bill.payment_status == "Paid")
        .scalar()
        or 0.0
    )
    return {"total": float(total)}


@router.post("/bill", status_code=status.HTTP_201_CREATED)
def create_bill(
    payload: schemas.BillCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Create bill with 18% GST and mark as Paid."""
    appt = db.query(models.Appointment).filter(models.Appointment.id == payload.appointment_id).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")

    existing_bill = db.query(models.Bill).filter(models.Bill.appointment_id == appt.id).first()
    if existing_bill:
        raise HTTPException(status_code=409, detail=f"Bill already exists (ID: {existing_bill.id}).")

    consultation_fee = float(payload.consultation_fee or 0.0)
    lab_charges = float(payload.lab_charges or 0.0)
    misc_charges = float(payload.room_or_misc_charges or 0.0)
    subtotal = consultation_fee + lab_charges + misc_charges
    gst_amount = round(subtotal * 0.18, 2)
    total_amount = round(subtotal + gst_amount, 2)

    bill = models.Bill(
        appointment_id=appt.id,
        patient_id=appt.patient_id,
        consultation_fee=consultation_fee,
        lab_charges=lab_charges,
        room_or_misc_charges=misc_charges,
        gst_amount=gst_amount,
        total_amount=total_amount,
        payment_status="Paid",
        payment_mode=payload.payment_mode or "Cash",
    )
    db.add(bill)
    db.flush()
    db.add(models.AuditLog(
        user_id=current_user.id,
        action=f"Generated Bill #{bill.id} (₹{total_amount:.2f}, {bill.payment_mode})",
        timestamp=datetime.utcnow(),
    ))
    db.commit()
    db.refresh(bill)

    return {
        "id": bill.id,
        "bill_id": bill.id,
        "appointment_id": bill.appointment_id,
        "patient_id": bill.patient_id,
        "consultation_fee": consultation_fee,
        "lab_charges": lab_charges,
        "room_or_misc_charges": misc_charges,
        "gst_amount": gst_amount,
        "total_amount": total_amount,
        "payment_status": bill.payment_status,
        "payment_mode": bill.payment_mode,
        "message": "Bill created and marked as Paid.",
    }


@router.get("/bill/{appointment_id}")
def get_bill_by_appointment(appointment_id: int, db: Session = Depends(get_db)):
    bill = db.query(models.Bill).filter(models.Bill.appointment_id == appointment_id).first()
    if not bill:
        raise HTTPException(status_code=404, detail="No bill found for this appointment.")
    return bill


@router.get("/bill/{bill_id}/pdf")
def get_bill_pdf(bill_id: int, db: Session = Depends(get_db)):
    bill = db.query(models.Bill).filter(models.Bill.id == bill_id).first()
    if not bill:
        raise HTTPException(status_code=404, detail="Bill not found.")

    appt = bill.appointment
    patient = bill.patient
    doctor = appt.doctor if appt else None
    dept = doctor.department if doctor else None

    pdf_bytes = pdf_generator.generate_bill_pdf({
        "bill_number": f"BL-{bill.id:05d}",
        "bill_date": bill.created_at.strftime("%d-%b-%Y") if bill.created_at else date.today().strftime("%d-%b-%Y"),
        "patient_name": patient.full_name if patient else "N/A",
        "patient_id": f"P-{patient.id:04d}" if patient else "N/A",
        "age": str(patient.age) if patient and patient.age else "N/A",
        "gender": patient.gender if patient and patient.gender else "N/A",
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
        headers={"Content-Disposition": f'attachment; filename="bill_{bill_id}.pdf"'},
    )


@router.get("/doctors")
def list_doctors(db: Session = Depends(get_db)):
    doctors = db.query(models.Doctor).filter(models.Doctor.is_available == True).all()
    return [
        {
            "id": d.id,
            "doctor_id": d.id,
            "name": d.user.full_name if d.user else "Doctor",
            "full_name": d.user.full_name if d.user else "Doctor",
            "specialization": d.specialization,
            "qualification": d.qualification,
            "department": d.department.name if d.department else None,
            "department_id": d.department_id,
            "consultation_fee": d.department.base_consultation_fee if d.department else 500.0,
            "available_days": d.available_days,
        }
        for d in doctors
    ]
