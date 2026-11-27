"""
HMS Triage Model
================
Symptom-to-department classifier using TF-IDF + Logistic Regression.
Trains on import from inline data — no external files required.
"""

from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
import numpy as np

# ---------------------------------------------------------------------------
# 1. Training Data
# ---------------------------------------------------------------------------

TRAINING_DATA = [
    # ── Cardiology ──────────────────────────────────────────────────────────
    ("chest pain", "Cardiology"),
    ("palpitations", "Cardiology"),
    ("shortness of breath", "Cardiology"),
    ("heart racing", "Cardiology"),
    ("irregular heartbeat", "Cardiology"),
    ("chest tightness", "Cardiology"),
    ("swollen ankles", "Cardiology"),
    ("high blood pressure", "Cardiology"),
    ("fatigue with chest pain", "Cardiology"),
    ("dizziness with chest pain", "Cardiology"),
    ("angina", "Cardiology"),
    ("breathlessness on exertion", "Cardiology"),
    ("rapid heartbeat", "Cardiology"),
    ("slow heartbeat", "Cardiology"),
    ("heart fluttering", "Cardiology"),
    ("chest pressure", "Cardiology"),
    ("left arm pain with chest discomfort", "Cardiology"),
    ("hypertension", "Cardiology"),
    ("cardiovascular symptoms", "Cardiology"),
    ("arrhythmia", "Cardiology"),
    ("heart murmur", "Cardiology"),
    ("swelling in legs due to heart", "Cardiology"),

    # ── Orthopedics ──────────────────────────────────────────────────────────
    ("joint pain", "Orthopedics"),
    ("knee pain", "Orthopedics"),
    ("back pain", "Orthopedics"),
    ("fracture", "Orthopedics"),
    ("bone pain", "Orthopedics"),
    ("muscle stiffness", "Orthopedics"),
    ("shoulder pain", "Orthopedics"),
    ("ankle sprain", "Orthopedics"),
    ("arthritis", "Orthopedics"),
    ("hip pain", "Orthopedics"),
    ("neck pain", "Orthopedics"),
    ("sports injury", "Orthopedics"),
    ("swollen joints", "Orthopedics"),
    ("difficulty walking", "Orthopedics"),
    ("arm pain", "Orthopedics"),
    ("wrist pain", "Orthopedics"),
    ("lower back pain", "Orthopedics"),
    ("upper back pain", "Orthopedics"),
    ("broken bone", "Orthopedics"),
    ("muscle cramp", "Orthopedics"),
    ("spinal pain", "Orthopedics"),
    ("elbow pain", "Orthopedics"),
    ("foot pain", "Orthopedics"),
    ("tendon pain", "Orthopedics"),
    ("ligament tear", "Orthopedics"),
    ("disc herniation", "Orthopedics"),
    ("osteoporosis", "Orthopedics"),
    ("rheumatoid joint pain", "Orthopedics"),
    ("stiff neck", "Orthopedics"),

    # ── Pediatrics ───────────────────────────────────────────────────────────
    ("fever in child", "Pediatrics"),
    ("child vomiting", "Pediatrics"),
    ("infant crying", "Pediatrics"),
    ("child rash", "Pediatrics"),
    ("childhood asthma", "Pediatrics"),
    ("growth problems", "Pediatrics"),
    ("vaccination", "Pediatrics"),
    ("child ear pain", "Pediatrics"),
    ("child cough", "Pediatrics"),
    ("bedwetting", "Pediatrics"),
    ("child stomach ache", "Pediatrics"),
    ("child cold", "Pediatrics"),
    ("neonatal jaundice", "Pediatrics"),
    ("child seizure", "Pediatrics"),
    ("baby not feeding", "Pediatrics"),
    ("infant fever", "Pediatrics"),
    ("child diarrhea", "Pediatrics"),
    ("delayed milestones", "Pediatrics"),
    ("child weight loss", "Pediatrics"),
    ("newborn jaundice", "Pediatrics"),
    ("child allergy", "Pediatrics"),
    ("toddler fever", "Pediatrics"),
    ("kids cold and flu", "Pediatrics"),
    ("child behavioral issues", "Pediatrics"),
    ("baby crying and mild fever", "Pediatrics"),
    ("baby fever", "Pediatrics"),
    ("infant crying with fever", "Pediatrics"),

    # ── General Medicine ──────────────────────────────────────────────────────
    ("fever", "General Medicine"),
    ("cold", "General Medicine"),
    ("cough", "General Medicine"),
    ("headache", "General Medicine"),
    ("fatigue", "General Medicine"),
    ("body ache", "General Medicine"),
    ("sore throat", "General Medicine"),
    ("runny nose", "General Medicine"),
    ("nausea", "General Medicine"),
    ("stomach pain", "General Medicine"),
    ("diarrhea", "General Medicine"),
    ("vomiting", "General Medicine"),
    ("weakness", "General Medicine"),
    ("loss of appetite", "General Medicine"),
    ("mild fever", "General Medicine"),
    ("general checkup", "General Medicine"),
    ("viral infection", "General Medicine"),
    ("food poisoning", "General Medicine"),
    ("indigestion", "General Medicine"),
    ("bloating", "General Medicine"),
    ("constipation", "General Medicine"),
    ("dehydration", "General Medicine"),
    ("flu symptoms", "General Medicine"),
    ("common cold symptoms", "General Medicine"),
    ("low energy", "General Medicine"),
    ("malaise", "General Medicine"),
    ("upset stomach", "General Medicine"),
    ("acidity", "General Medicine"),

    # ── Neurology ────────────────────────────────────────────────────────────
    ("severe headache", "Neurology"),
    ("migraine", "Neurology"),
    ("seizure", "Neurology"),
    ("numbness", "Neurology"),
    ("tingling sensation", "Neurology"),
    ("memory loss", "Neurology"),
    ("dizziness", "Neurology"),
    ("vertigo", "Neurology"),
    ("tremors", "Neurology"),
    ("paralysis", "Neurology"),
    ("stroke symptoms", "Neurology"),
    ("confusion", "Neurology"),
    ("vision problems", "Neurology"),
    ("nerve pain", "Neurology"),
    ("epilepsy", "Neurology"),
    ("fainting", "Neurology"),
    ("loss of consciousness", "Neurology"),
    ("balance problems", "Neurology"),
    ("facial numbness", "Neurology"),
    ("chronic headache", "Neurology"),
    ("brain fog", "Neurology"),
    ("coordination problems", "Neurology"),
    ("slurred speech", "Neurology"),
    ("sudden weakness one side", "Neurology"),
    ("neuropathy", "Neurology"),
    ("involuntary movements", "Neurology"),

    # ── Dermatology ──────────────────────────────────────────────────────────
    ("skin rash", "Dermatology"),
    ("acne", "Dermatology"),
    ("eczema", "Dermatology"),
    ("psoriasis", "Dermatology"),
    ("skin allergy", "Dermatology"),
    ("itching", "Dermatology"),
    ("hives", "Dermatology"),
    ("skin infection", "Dermatology"),
    ("hair loss", "Dermatology"),
    ("nail problems", "Dermatology"),
    ("dry skin", "Dermatology"),
    ("skin lesions", "Dermatology"),
    ("ringworm", "Dermatology"),
    ("fungal infection", "Dermatology"),
    ("wound healing", "Dermatology"),
    ("blistering", "Dermatology"),
    ("redness on skin", "Dermatology"),
    ("skin peeling", "Dermatology"),
    ("warts", "Dermatology"),
    ("mole changes", "Dermatology"),
    ("dandruff", "Dermatology"),
    ("seborrheic dermatitis", "Dermatology"),
    ("contact dermatitis", "Dermatology"),
    ("urticaria", "Dermatology"),
    ("alopecia", "Dermatology"),
    ("pigmentation issues", "Dermatology"),
]

DEPARTMENTS = [
    "Cardiology",
    "Orthopedics",
    "Pediatrics",
    "General Medicine",
    "Neurology",
    "Dermatology",
]

# ---------------------------------------------------------------------------
# 2. Build & train the pipeline at import time
# ---------------------------------------------------------------------------

_X_train = [symptom for symptom, _ in TRAINING_DATA]
_y_train = [label for _, label in TRAINING_DATA]

_pipeline = Pipeline([
    ("tfidf", TfidfVectorizer(ngram_range=(1, 2), stop_words="english")),
    ("clf", LogisticRegression(max_iter=500, C=3.0, solver="lbfgs",
                               random_state=42)),
])

_pipeline.fit(_X_train, _y_train)

# ---------------------------------------------------------------------------
# 3. Prediction function
# ---------------------------------------------------------------------------

CONFIDENCE_THRESHOLD = 0.30
FALLBACK_DEPARTMENT = "General Medicine"


def predict(symptoms: str) -> dict:
    """
    Predict the most suitable hospital department for the given symptom string.

    Parameters
    ----------
    symptoms : str
        Free-text description of the patient's symptoms.

    Returns
    -------
    dict
        {
            "department":  str,          # top predicted department
            "confidence":  float,        # probability of top class (0-1)
            "all_scores":  dict[str, float]  # probability per department
        }
    """
    symptoms = symptoms.strip()
    if not symptoms:
        return {
            "department": FALLBACK_DEPARTMENT,
            "confidence": 0.0,
            "all_scores": {dept: 0.0 for dept in DEPARTMENTS},
        }

    proba = _pipeline.predict_proba([symptoms])[0]
    classes = _pipeline.classes_

    all_scores = {cls: round(float(p), 4) for cls, p in zip(classes, proba)}

    top_idx = int(np.argmax(proba))
    top_dept = classes[top_idx]
    top_conf = round(float(proba[top_idx]), 2)

    # Keyword fallback when model is not confident enough
    if top_conf < CONFIDENCE_THRESHOLD:
        top_dept = FALLBACK_DEPARTMENT
        top_conf = round(float(all_scores.get(FALLBACK_DEPARTMENT, 0.0)), 2)

    return {
        "department": top_dept,
        "confidence": top_conf,
        "all_scores": all_scores,
    }


# ---------------------------------------------------------------------------
# 4. Quick self-test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    test_cases = [
        "I have chest pain and my heart is racing",
        "My knee hurts after a sports injury",
        "My baby has been crying and has a mild fever",
        "I keep getting severe migraines and dizziness",
        "Itchy skin rash with small red bumps",
    ]

    print("=" * 60)
    print("HMS Triage Model — Example Predictions")
    print("=" * 60)

    for symptoms in test_cases:
        result = predict(symptoms)
        print(f"\nSymptoms  : {symptoms}")
        print(f"Department: {result['department']}")
        print(f"Confidence: {result['confidence']:.0%}")
        print("All scores:")
        for dept, score in sorted(result["all_scores"].items(),
                                   key=lambda x: x[1], reverse=True):
            bar = "█" * int(score * 30)
            print(f"  {dept:<18} {score:.4f}  {bar}")

    print("\n" + "=" * 60)
    print("Model trained successfully on", len(TRAINING_DATA), "samples.")
    print("Departments:", ", ".join(DEPARTMENTS))
