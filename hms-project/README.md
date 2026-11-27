# 🏥 Smart Systems for Smarter Healthcare — Hospital Management System (HMS)

A complete, role-based **Hospital Management System (HMS)** web application built as an academic **B.Tech CSE (AIML)** mini-project. It integrates a **FastAPI** REST backend, **SQLite / SQLAlchemy** ORM, **JWT Role-Based Access Control (RBAC)**, a **scikit-learn AI Symptom Triage** module, automated **ReportLab PDF** generation (Bills in ₹ INR & E-Prescriptions), and a responsive **Bootstrap 5** multi-role frontend.

---

## ✨ Key Features

- **🔐 JWT Role-Based Access Control (RBAC):** Secure authentication supporting 4 distinct roles: `admin`, `doctor`, `receptionist`, and `patient`.
- **🤖 AI Symptom Checker & Department Recommender:** `scikit-learn` TF-IDF + Logistic Regression pipeline (`ml/triage_model.py`) predicting the recommended hospital department with confidence scores and one-click appointment prefill.
- **📺 Public Live OP Token Display Board:** Real-time lobby display on `index.html` polling `/api/public/queue` every 10 seconds.
- **🧾 Automated Billing & PDF Receipts (₹ INR):** Automatic 18% GST calculation, multiple payment modes (`Cash`, `UPI`, `Card`), and downloadable formatted PDF invoices via `reportlab`.
- **💊 Digital E-Prescriptions (PDF):** Doctors view patient demographics, allergies, and visit history, prescribe multiple medicines, recommend lab tests, auto-complete consultations, and generate downloadable PDF prescriptions.
- **📊 Admin Analytics & Audit Trail:** Live KPI cards, department fee management, staff creation, and system audit logs.

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|------------|
| **Backend API** | Python 3.11+, FastAPI, Uvicorn, Swagger UI (`/docs`) |
| **Database & ORM** | SQLite (default) via SQLAlchemy ORM (easily switchable to MySQL via `DATABASE_URL` in `backend/database.py`) |
| **Authentication** | JWT (`python-jose`), bcrypt password hashing (`passlib[bcrypt]` / `bcrypt`) |
| **AIML Triage** | `scikit-learn` (`TfidfVectorizer` + `LogisticRegression`), `numpy` |
| **PDF Generation** | `reportlab` |
| **Frontend** | HTML5, CSS3, Bootstrap 5, Vanilla JavaScript (Fetch API) |

---

## 📁 Project Structure

```text
hms-project/
├── backend/
│   ├── main.py              # FastAPI entry point, CORS, static mount, seed trigger
│   ├── database.py          # SQLAlchemy engine & session
│   ├── models.py            # Normalized 8-table ORM schema
│   ├── schemas.py           # Pydantic request/response schemas
│   ├── auth.py              # JWT & role dependencies
│   ├── seed.py              # Auto-seed Admin, 4 Doctors, 2 Receptionists, 3 Patients & Appointments
│   ├── pdf_generator.py     # ReportLab PDF invoice (₹) & e-prescription generator
│   └── routers/
│       ├── auth_router.py
│       ├── admin_router.py
│       ├── doctor_router.py
│       ├── receptionist_router.py
│       ├── patient_router.py
│       └── ml_router.py
├── ml/
│   └── triage_model.py      # Scikit-learn symptom-to-department classifier
├── frontend/
│   ├── index.html           # Landing page + Login/Register modal + Live OP Token Board
│   ├── admin.html           # Admin dashboard
│   ├── doctor.html          # Doctor queue & e-prescription portal
│   ├── receptionist.html    # Walk-in registration, live OP queue & billing
│   ├── patient.html         # Patient portal with AI symptom checker & PDF downloads
│   ├── css/style.css
│   └── js/
│       ├── api.js
│       ├── admin.js
│       ├── doctor.js
│       ├── receptionist.js
│       └── patient.js
├── requirements.txt
└── README.md
```

---

## 🚀 Quick Start

1. **Install dependencies:**
   ```bash
   cd hms-project
   pip install -r requirements.txt
   ```

2. **Start the FastAPI server:**
   ```bash
   cd backend
   python main.py
   ```
   The database (`hms.db`) is automatically created and seeded on first startup.

3. **Open the application:**
   - **Web App:** http://localhost:8000/
   - **Swagger API Docs:** http://localhost:8000/docs

---

## 🔑 Default Seeded Login Credentials

| Role | Email | Password |
|------|-------|----------|
| **Admin** | `admin@hms.com` | `Admin@123` |
| **Doctor (Cardiology)** | `arjun.sharma@hms.com` | `Doctor@123` |
| **Doctor (Orthopedics)** | `priya.nair@hms.com` | `Doctor@123` |
| **Doctor (Pediatrics)** | `rohit.verma@hms.com` | `Doctor@123` |
| **Doctor (Neurology)** | `sneha.kapoor@hms.com` | `Doctor@123` |
| **Receptionist** | `recept@hms.com` | `Recept@123` |
| **Patient** | `ravi.kumar@example.com` | `Patient@123` |

---

## 🤖 AI Triage Module (`ml/triage_model.py`)

- **Algorithm:** `Pipeline([("tfidf", TfidfVectorizer(ngram_range=(1, 2), stop_words="english")), ("clf", LogisticRegression(max_iter=500))])`
- **Supported Departments:** Cardiology, Orthopedics, Pediatrics, General Medicine, Neurology, Dermatology
- **Endpoint:** `POST /api/ml/predict-department` with `{ "symptoms": "..." }` -> returns `{ "department", "confidence", "all_scores" }`.
- **Fallback:** Predictions with confidence `< 0.30` fall back cleanly to `General Medicine`.

---

## 📄 License

MIT License

