from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from database import get_db
import models, schemas
from auth import get_current_user, get_password_hash, verify_password, create_access_token

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)


@router.post(
    "/register",
    response_model=schemas.UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
def register(user_in: schemas.UserCreate, db: Session = Depends(get_db)):
    """Create a new user and auto-create a Patient profile when role is patient."""
    existing = db.query(models.User).filter(models.User.email == user_in.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this e-mail address already exists.",
        )

    role = (user_in.role or "patient").lower()
    if role not in ("admin", "doctor", "receptionist", "patient"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid role. Must be admin, doctor, receptionist, or patient.",
        )

    new_user = models.User(
        full_name=user_in.full_name,
        email=user_in.email,
        password_hash=get_password_hash(user_in.password),
        role=role,
        phone=user_in.phone,
    )
    db.add(new_user)
    db.flush()

    if role == "patient":
        db.add(
            models.Patient(
                user_id=new_user.id,
                full_name=new_user.full_name,
                phone=user_in.phone,
            )
        )

    db.add(
        models.AuditLog(
            user_id=new_user.id,
            action=f"Registered new {role} account: {new_user.email}",
            timestamp=datetime.utcnow(),
        )
    )
    db.commit()
    db.refresh(new_user)
    return new_user


@router.post("/token", summary="OAuth2 form-based login")
def token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """OAuth2 password flow endpoint used by Swagger UI."""
    user = db.query(models.User).filter(models.User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect e-mail or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(data={"sub": str(user.id), "role": user.role})
    db.add(
        models.AuditLog(
            user_id=user.id,
            action=f"OAuth2 login ({user.role}): {user.email}",
            timestamp=datetime.utcnow(),
        )
    )
    db.commit()
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/login", summary="JSON login")
def login(credentials: schemas.LoginRequest, db: Session = Depends(get_db)):
    """Authenticate user with email & password and return JWT + user info."""
    user = db.query(models.User).filter(models.User.email == credentials.email).first()
    if not user or not verify_password(credentials.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect e-mail or password.",
        )

    access_token = create_access_token(data={"sub": str(user.id), "role": user.role})
    db.add(
        models.AuditLog(
            user_id=user.id,
            action=f"User login ({user.role}): {user.email}",
            timestamp=datetime.utcnow(),
        )
    )
    db.commit()

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "role": user.role,
            "full_name": user.full_name,
            "email": user.email,
        },
    }


@router.post("/logout", summary="Logout audit event")
def logout(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    db.add(
        models.AuditLog(
            user_id=current_user.id,
            action=f"User logout ({current_user.role}): {current_user.email}",
            timestamp=datetime.utcnow(),
        )
    )
    db.commit()
    return {"message": "Logged out"}


@router.get("/me", response_model=schemas.UserResponse, summary="Current user profile")
def me(current_user: models.User = Depends(get_current_user)):
    return current_user
