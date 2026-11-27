from pydantic import BaseModel, ConfigDict
from typing import Optional, List, Any
from datetime import date, datetime


# ──────────────────────────────────────────────
# USER & AUTH SCHEMAS
# ──────────────────────────────────────────────

class UserCreate(BaseModel):
    full_name: str
    email: str
    password: str
    role: Optional[str] = "patient"
    phone: Optional[str] = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: str
    phone: Optional[str] = None
    created_at: datetime


class LoginRequest(BaseModel):
    email: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str


# ──────────────────────────────────────────────
# DEPARTMENT SCHEMAS
# ──────────────────────────────────────────────

class DepartmentCreate(BaseModel):
    name: str
    description: Optional[str] = None
    base_consultation_fee: float = 500.0


class DepartmentUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    base_consultation_fee: Optional[float] = None


class DepartmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: Optional[str] = None
    base_consultation_fee: float


# ──────────────────────────────────────────────
# DOCTOR & STAFF SCHEMAS
# ──────────────────────────────────────────────

class DoctorCreate(BaseModel):
    user_id: int
    department_id: int
    specialization: str
    qualification: str
    available_days: Optional[str] = "Mon,Tue,Wed,Thu,Fri"
    slot_duration_mins: Optional[int] = 15
    is_available: Optional[bool] = True


class DoctorStaffCreate(BaseModel):
    full_name: str
    email: str
    password: str
    phone: Optional[str] = None
    department_id: int
    specialization: Optional[str] = None
    qualification: Optional[str] = None
    available_days: Optional[str] = "Mon,Tue,Wed,Thu,Fri"
    slot_duration_mins: Optional[int] = 15
    is_available: Optional[bool] = True


class ReceptionistCreate(BaseModel):
    full_name: str
    email: str
    password: str
    phone: Optional[str] = None


class DoctorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    department_id: int
    specialization: Optional[str] = None
    qualification: Optional[str] = None
    available_days: Optional[str] = None
    slot_duration_mins: Optional[int] = 15
    is_available: bool = True
    user: Optional[UserResponse] = None
    department: Optional[DepartmentResponse] = None


# ──────────────────────────────────────────────
# PATIENT SCHEMAS
# ──────────────────────────────────────────────

class PatientCreate(BaseModel):
    user_id: Optional[int] = None
    full_name: str
    age: Optional[int] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    phone: Optional[str] = None
    allergies: Optional[str] = None
    medical_history: Optional[str] = None


class PatientProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    phone: Optional[str] = None
    allergies: Optional[str] = None
    medical_history: Optional[str] = None


class PatientResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: Optional[int] = None
    full_name: str
    age: Optional[int] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    phone: Optional[str] = None
    allergies: Optional[str] = None
    medical_history: Optional[str] = None


# ──────────────────────────────────────────────
# APPOINTMENT SCHEMAS
# ──────────────────────────────────────────────

class AppointmentCreate(BaseModel):
    patient_id: Optional[int] = None
    doctor_id: int
    appointment_date: date
    time_slot: str = "09:00 AM"
    symptoms: Optional[str] = None


class AppointmentStatusUpdate(BaseModel):
    status: str


class AppointmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: int
    doctor_id: int
    appointment_date: date
    time_slot: str
    symptoms: Optional[str] = None
    token_number: Optional[int] = None
    status: str
    created_at: Optional[datetime] = None


# ──────────────────────────────────────────────
# PRESCRIPTION SCHEMAS
# ──────────────────────────────────────────────

class PrescriptionCreate(BaseModel):
    appointment_id: int
    doctor_id: Optional[int] = None
    patient_id: Optional[int] = None
    diagnosis: Optional[str] = None
    medicines_json: Optional[str] = None
    medicines: Optional[List[Any]] = None
    lab_tests_recommended: Optional[str] = None
    follow_up_date: Optional[date] = None
    notes: Optional[str] = None


class PrescriptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    appointment_id: int
    doctor_id: int
    patient_id: int
    diagnosis: Optional[str] = None
    medicines_json: Optional[str] = None
    lab_tests_recommended: Optional[str] = None
    follow_up_date: Optional[date] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None


# ──────────────────────────────────────────────
# BILL SCHEMAS
# ──────────────────────────────────────────────

class BillCreate(BaseModel):
    appointment_id: int
    patient_id: Optional[int] = None
    consultation_fee: float
    lab_charges: Optional[float] = 0.0
    room_or_misc_charges: Optional[float] = 0.0
    payment_mode: Optional[str] = "Cash"


class BillResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    appointment_id: int
    patient_id: int
    consultation_fee: float
    lab_charges: Optional[float] = 0.0
    room_or_misc_charges: Optional[float] = 0.0
    gst_amount: Optional[float] = None
    total_amount: Optional[float] = None
    payment_mode: Optional[str] = None
    payment_status: Optional[str] = None
    created_at: Optional[datetime] = None


# ──────────────────────────────────────────────
# ML PREDICTION SCHEMAS
# ──────────────────────────────────────────────

class MLPredictRequest(BaseModel):
    symptoms: str


class MLPredictResponse(BaseModel):
    department: str
    confidence: float
    all_scores: dict
