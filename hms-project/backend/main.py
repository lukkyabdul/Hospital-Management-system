import sys
from pathlib import Path
from datetime import date

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

import uvicorn
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import engine, get_db
import models
from seed import seed_database

from routers.auth_router import router as auth_router
from routers.admin_router import router as admin_router
from routers.doctor_router import router as doctor_router
from routers.receptionist_router import router as receptionist_router
from routers.patient_router import router as patient_router
from routers.ml_router import router as ml_router

app = FastAPI(
    title="Smart Systems for Smarter Healthcare",
    description="Hospital Management System (HMS) with AI Symptom Triage & Automated PDF Generation",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    models.Base.metadata.create_all(bind=engine)
    seed_database()


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok"}


@app.get("/api/public/queue", tags=["Public Display"])
def public_queue_board(db: Session = Depends(get_db)):
    """Public read-only OP token display board for the lobby / landing page."""
    today = date.today()
    appointments = (
        db.query(models.Appointment)
        .filter(models.Appointment.appointment_date == today)
        .order_by(models.Appointment.token_number.asc())
        .all()
    )
    result = []
    for appt in appointments:
        dept_name = (
            appt.doctor.department.name
            if appt.doctor and appt.doctor.department
            else "General Medicine"
        )
        doc_name = (
            appt.doctor.user.full_name
            if appt.doctor and appt.doctor.user
            else "Doctor"
        )
        result.append({
            "appointment_id": appt.id,
            "token_number": appt.token_number,
            "department": dept_name,
            "doctor_name": doc_name,
            "status": appt.status,
            "time_slot": appt.time_slot,
        })
    return result


@app.get("/api/stats/summary", tags=["Public Display"])
def public_stats_summary(db: Session = Depends(get_db)):
    """Public summary counts for the landing page hero cards."""
    today = date.today()
    total_patients = db.query(func.count(models.Patient.id)).scalar() or 0
    active_doctors = (
        db.query(func.count(models.Doctor.id))
        .filter(models.Doctor.is_available == True)
        .scalar()
        or 0
    )
    appointments_today = (
        db.query(func.count(models.Appointment.id))
        .filter(models.Appointment.appointment_date == today)
        .scalar()
        or 0
    )
    waiting_today = (
        db.query(func.count(models.Appointment.id))
        .filter(
            models.Appointment.appointment_date == today,
            models.Appointment.status == "Waiting",
        )
        .scalar()
        or 0
    )
    return {
        "total_patients": total_patients,
        "active_doctors": active_doctors,
        "appointments_today": appointments_today,
        "avg_wait_minutes": waiting_today * 15,
    }


app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(doctor_router)
app.include_router(receptionist_router)
app.include_router(patient_router)
app.include_router(ml_router)

frontend_dir = Path(__file__).parent.parent / "frontend"
if frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
