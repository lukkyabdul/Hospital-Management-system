from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from database import get_db
import models, schemas
from auth import get_current_user, require_role, get_password_hash

router = APIRouter(
    prefix="/api/admin",
    tags=["Admin"],
    dependencies=[Depends(require_role("admin"))],
)


@router.get("/dashboard")
def get_dashboard(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Return high-level KPIs for the admin dashboard."""
    total_patients = db.query(func.count(models.Patient.id)).scalar() or 0
    active_doctors = (
        db.query(func.count(models.Doctor.id))
        .filter(models.Doctor.is_available == True)
        .scalar()
        or 0
    )
    today = date.today()
    todays_op_count = (
        db.query(func.count(models.Appointment.id))
        .filter(models.Appointment.appointment_date == today)
        .scalar()
        or 0
    )
    total_revenue = (
        db.query(func.sum(models.Bill.total_amount))
        .filter(models.Bill.payment_status == "Paid")
        .scalar()
        or 0.0
    )
    total_departments = db.query(func.count(models.Department.id)).scalar() or 0
    total_receptionists = (
        db.query(func.count(models.User.id))
        .filter(models.User.role == "receptionist")
        .scalar()
        or 0
    )

    return {
        "total_patients": total_patients,
        "active_doctors": active_doctors,
        "todays_op_count": todays_op_count,
        "total_revenue": float(total_revenue),
        "total_departments": total_departments,
        "total_receptionists": total_receptionists,
    }


@router.get("/departments")
def list_departments(db: Session = Depends(get_db)):
    depts = db.query(models.Department).order_by(models.Department.id.asc()).all()
    result = []
    for d in depts:
        doc_count = (
            db.query(func.count(models.Doctor.id))
            .filter(models.Doctor.department_id == d.id)
            .scalar()
            or 0
        )
        result.append({
            "id": d.id,
            "name": d.name,
            "description": d.description,
            "base_consultation_fee": d.base_consultation_fee,
            "doctor_count": doc_count,
        })
    return result


@router.post("/departments", status_code=status.HTTP_201_CREATED)
def create_department(
    payload: schemas.DepartmentCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    existing = (
        db.query(models.Department)
        .filter(models.Department.name == payload.name)
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A department with this name already exists.",
        )

    dept = models.Department(
        name=payload.name,
        description=payload.description,
        base_consultation_fee=payload.base_consultation_fee,
    )
    db.add(dept)
    db.add(models.AuditLog(
        user_id=current_user.id,
        action=f"Created department: {payload.name} (₹{payload.base_consultation_fee})",
        timestamp=datetime.utcnow(),
    ))
    db.commit()
    db.refresh(dept)
    return dept


@router.put("/departments/{dept_id}")
def update_department(
    dept_id: int,
    payload: schemas.DepartmentUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    dept = db.query(models.Department).filter(models.Department.id == dept_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found.")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(dept, field, value)

    db.add(models.AuditLog(
        user_id=current_user.id,
        action=f"Updated department: {dept.name}",
        timestamp=datetime.utcnow(),
    ))
    db.commit()
    db.refresh(dept)
    return dept


@router.delete("/departments/{dept_id}")
def delete_department(
    dept_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    dept = db.query(models.Department).filter(models.Department.id == dept_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found.")
    doc_count = db.query(models.Doctor).filter(models.Doctor.department_id == dept_id).count()
    if doc_count > 0:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete department with assigned doctors.",
        )
    name = dept.name
    db.delete(dept)
    db.add(models.AuditLog(
        user_id=current_user.id,
        action=f"Deleted department: {name}",
        timestamp=datetime.utcnow(),
    ))
    db.commit()
    return {"message": f"Department '{name}' deleted."}


@router.get("/staff")
def list_staff(db: Session = Depends(get_db)):
    doctors = (
        db.query(models.Doctor, models.User, models.Department)
        .join(models.User, models.Doctor.user_id == models.User.id)
        .join(models.Department, models.Doctor.department_id == models.Department.id)
        .all()
    )
    receptionists = (
        db.query(models.User)
        .filter(models.User.role == "receptionist")
        .all()
    )

    doctor_list = [
        {
            "id": doctor.id,
            "doctor_id": doctor.id,
            "user_id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "department_id": doctor.department_id,
            "department_name": dept.name,
            "specialization": doctor.specialization,
            "qualification": doctor.qualification,
            "available_days": doctor.available_days,
            "slot_duration_mins": doctor.slot_duration_mins,
            "is_available": doctor.is_available,
            "role": "doctor",
        }
        for doctor, user, dept in doctors
    ]

    receptionist_list = [
        {
            "id": r.id,
            "user_id": r.id,
            "full_name": r.full_name,
            "email": r.email,
            "phone": r.phone,
            "role": "receptionist",
            "created_at": r.created_at,
        }
        for r in receptionists
    ]

    return {"doctors": doctor_list, "receptionists": receptionist_list}


@router.post("/staff/doctor", status_code=status.HTTP_201_CREATED)
def create_doctor_staff(
    payload: schemas.DoctorStaffCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if db.query(models.User).filter(models.User.email == payload.email).first():
        raise HTTPException(status_code=409, detail="Email already registered.")

    dept = db.query(models.Department).filter(models.Department.id == payload.department_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found.")

    new_user = models.User(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=get_password_hash(payload.password),
        role="doctor",
        phone=payload.phone,
    )
    db.add(new_user)
    db.flush()

    new_doctor = models.Doctor(
        user_id=new_user.id,
        department_id=payload.department_id,
        specialization=payload.specialization,
        qualification=payload.qualification,
        available_days=payload.available_days,
        slot_duration_mins=payload.slot_duration_mins or 15,
        is_available=payload.is_available if payload.is_available is not None else True,
    )
    db.add(new_doctor)
    db.add(models.AuditLog(
        user_id=current_user.id,
        action=f"Created doctor account: {payload.full_name} ({dept.name})",
        timestamp=datetime.utcnow(),
    ))
    db.commit()
    db.refresh(new_doctor)

    return {
        "message": "Doctor account created successfully.",
        "user_id": new_user.id,
        "doctor_id": new_doctor.id,
        "email": new_user.email,
    }


@router.post("/staff/receptionist", status_code=status.HTTP_201_CREATED)
def create_receptionist_staff(
    payload: schemas.ReceptionistCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if db.query(models.User).filter(models.User.email == payload.email).first():
        raise HTTPException(status_code=409, detail="Email already registered.")

    new_user = models.User(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=get_password_hash(payload.password),
        role="receptionist",
        phone=payload.phone,
    )
    db.add(new_user)
    db.add(models.AuditLog(
        user_id=current_user.id,
        action=f"Created receptionist account: {payload.full_name}",
        timestamp=datetime.utcnow(),
    ))
    db.commit()
    db.refresh(new_user)

    return {
        "message": "Receptionist account created successfully.",
        "user_id": new_user.id,
        "email": new_user.email,
    }


@router.delete("/staff/{role}/{staff_id}")
def delete_staff(
    role: str,
    staff_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if role == "doctor":
        doc = db.query(models.Doctor).filter(models.Doctor.id == staff_id).first()
        if not doc:
            raise HTTPException(status_code=404, detail="Doctor not found.")
        user = db.query(models.User).filter(models.User.id == doc.user_id).first()
        name = user.full_name if user else f"Doctor #{staff_id}"
        db.delete(doc)
        if user:
            db.delete(user)
    elif role == "receptionist":
        user = db.query(models.User).filter(
            models.User.id == staff_id, models.User.role == "receptionist"
        ).first()
        if not user:
            raise HTTPException(status_code=404, detail="Receptionist not found.")
        name = user.full_name
        db.delete(user)
    else:
        raise HTTPException(status_code=400, detail="Invalid staff role.")

    db.add(models.AuditLog(
        user_id=current_user.id,
        action=f"Deleted {role}: {name}",
        timestamp=datetime.utcnow(),
    ))
    db.commit()
    return {"message": f"{role.title()} deleted."}


@router.get("/audit-logs")
def get_audit_logs(limit: int = 100, db: Session = Depends(get_db)):
    logs = (
        db.query(models.AuditLog)
        .order_by(models.AuditLog.timestamp.desc())
        .limit(limit)
        .all()
    )
    result = []
    for l in logs:
        user = db.query(models.User).filter(models.User.id == l.user_id).first() if l.user_id else None
        result.append({
            "id": l.id,
            "user_id": l.user_id,
            "user_name": user.full_name if user else "System",
            "user_role": user.role if user else "system",
            "action": l.action,
            "timestamp": l.timestamp,
        })
    return result


@router.get("/all-patients")
def get_all_patients(db: Session = Depends(get_db)):
    return db.query(models.Patient).order_by(models.Patient.id.desc()).all()
