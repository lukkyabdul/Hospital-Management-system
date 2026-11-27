/**
 * MediFlow AI — Doctor EMR Console
 * Drives doctor.html using /api/doctor/* endpoints and api.js helpers.
 */

"use strict";

const QUEUE_REFRESH_INTERVAL_MS = 30000;
const TOKEN_KEY = "hms_token";

document.addEventListener("DOMContentLoaded", () => {
  checkAuth("doctor");

  const user = getUser();
  const nameEl = document.getElementById("doctor-display-name");
  if (nameEl) {
    nameEl.textContent = user?.full_name || localStorage.getItem("hms_user_name") || "Doctor";
  }

  const dateBadge = document.getElementById("todayDateBadge");
  if (dateBadge) {
    dateBadge.textContent = new Date().toLocaleDateString("en-IN", {
      weekday: "short",
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  }

  loadQueue();
  setInterval(loadQueue, QUEUE_REFRESH_INTERVAL_MS);

  document.getElementById("btn-logout")?.addEventListener("click", logout);

  document.querySelectorAll(".nav-link[data-section]").forEach((link) => {
    link.addEventListener("click", (e) => {
      e.preventDefault();
      const sec = link.dataset.section;
      document.querySelectorAll(".nav-link[data-section]").forEach((l) => l.classList.remove("active"));
      link.classList.add("active");

      document.getElementById("section-queue")?.classList.toggle("d-none", sec !== "queue");
      document.getElementById("section-profile")?.classList.toggle("d-none", sec !== "profile");

      const titleEl = document.getElementById("pageTitle");
      if (titleEl) titleEl.textContent = sec === "profile" ? "My Doctor Profile" : "Today's Patient Queue";

      if (sec === "profile") loadDoctorProfile();
      if (sec === "queue") loadQueue();
    });
  });

  const sidebar = document.getElementById("sidebar");
  const backdrop = document.getElementById("sidebarBackdrop");
  document.getElementById("mobileMenuBtn")?.addEventListener("click", () => {
    sidebar?.classList.toggle("open");
    backdrop?.classList.toggle("show");
  });
  backdrop?.addEventListener("click", () => {
    sidebar?.classList.remove("open");
    backdrop?.classList.remove("show");
  });
});

function authHeaders(extra = {}) {
  return {
    "Content-Type": "application/json",
    Authorization: `Bearer ${localStorage.getItem(TOKEN_KEY)}`,
    ...extra,
  };
}

async function loadQueue() {
  const container = document.getElementById("queue-container");
  if (!container) return;
  container.style.opacity = "0.65";

  try {
    const res = await fetch(`${API_BASE}/api/doctor/queue`, { headers: authHeaders() });
    if (!res.ok) await handleApiError(res);
    const data = await res.json();
    const patients = Array.isArray(data) ? data : data.queue ?? [];
    renderQueue(container, patients);
  } catch (err) {
    showToast("Failed to load queue: " + err.message, "danger");
  } finally {
    container.style.opacity = "1";
  }
}

function renderQueue(container, patients) {
  if (!patients.length) {
    container.innerHTML = `
      <div class="col-12 text-center py-5 text-muted bg-white rounded-3 shadow-sm">
        <i class="bi bi-clipboard2-pulse fs-1 d-block mb-2 text-info"></i>
        No patients in today's queue yet.
      </div>`;
    return;
  }

  container.innerHTML = patients.map((p) => buildPatientCard(p)).join("");
  container.querySelectorAll("[data-action='open-patient']").forEach((btn) => {
    btn.addEventListener("click", () =>
      openPatient(btn.dataset.patientId, btn.dataset.appointmentId)
    );
  });
}

function buildPatientCard(patient) {
  const statusBadge = buildStatusBadge(patient.status);
  const rxBtn = patient.prescription_id
    ? `<button class="btn btn-outline-success btn-sm w-100 mt-2" onclick="downloadPrescriptionPDF(${patient.prescription_id})">
         <i class="bi bi-file-earmark-pdf me-1"></i>Download Rx PDF
       </button>`
    : "";

  return `
    <div class="col-sm-6 col-xl-4">
      <div class="card h-100 shadow-sm border-0 patient-card" data-patient-id="${patient.patient_id}">
        <div class="card-header d-flex align-items-center justify-content-between bg-primary text-white py-2 px-3">
          <span class="fw-semibold">
            <i class="bi bi-person-fill me-1"></i>${escHtml(patient.name || patient.patient_name)}
          </span>
          <span class="badge bg-white text-primary fw-bold fs-6 rounded-pill">
            #${escHtml(String(patient.token_number ?? "—"))}
          </span>
        </div>
        <div class="card-body">
          <dl class="row mb-0 small">
            <dt class="col-4 text-muted">Age / Sex</dt>
            <dd class="col-8">${escHtml(String(patient.age ?? "—"))} / ${escHtml(patient.gender ?? "—")}</dd>
            <dt class="col-4 text-muted">Slot</dt>
            <dd class="col-8">${escHtml(patient.time_slot ?? "—")}</dd>
            <dt class="col-4 text-muted">Symptoms</dt>
            <dd class="col-8">${escHtml(patient.symptoms ?? patient.reason ?? "—")}</dd>
            <dt class="col-4 text-muted">Status</dt>
            <dd class="col-8">${statusBadge}</dd>
          </dl>
        </div>
        <div class="card-footer bg-transparent border-0 pb-3 px-3">
          <button class="btn btn-primary btn-sm w-100"
                  data-action="open-patient"
                  data-patient-id="${patient.patient_id}"
                  data-appointment-id="${patient.appointment_id ?? ""}">
            <i class="bi bi-clipboard2-check me-1"></i>Open &amp; Prescribe
          </button>
          ${rxBtn}
        </div>
      </div>
    </div>`;
}

function buildStatusBadge(status = "") {
  const map = {
    waiting: ["badge-waiting", "Waiting"],
    "in-consultation": ["badge-in-consultation", "In-Consultation"],
    in_progress: ["badge-in-consultation", "In-Consultation"],
    completed: ["badge-completed", "Completed"],
    cancelled: ["badge-cancelled", "Cancelled"],
  };
  const [cls, label] = map[String(status).toLowerCase()] ?? ["bg-secondary text-white", status || "Unknown"];
  return `<span class="badge rounded-pill px-3 py-1 ${cls}">${escHtml(label)}</span>`;
}

async function openPatient(patientId, appointmentId = "") {
  if (!patientId) return;
  const panel = document.getElementById("patient-detail-panel");
  if (panel) {
    panel.classList.remove("d-none");
    panel.innerHTML = `
      <div class="d-flex justify-content-center align-items-center py-5">
        <div class="spinner-border text-primary" role="status"></div>
      </div>`;
    panel.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  try {
    const qs = appointmentId ? `?appointment_id=${encodeURIComponent(appointmentId)}` : "";
    const res = await fetch(`${API_BASE}/api/doctor/patient/${patientId}${qs}`, {
      headers: authHeaders(),
    });
    if (!res.ok) await handleApiError(res);
    const patient = await res.json();
    renderPatientDetail(patient);
  } catch (err) {
    showToast("Failed to load patient: " + err.message, "danger");
    if (panel) {
      panel.innerHTML = `<div class="alert alert-danger">Could not load patient data.</div>`;
    }
  }
}

function renderPatientDetail(patient) {
  const panel = document.getElementById("patient-detail-panel");
  if (!panel) return;

  const historyRows = (patient.history ?? [])
    .map(
      (h) => `
      <tr>
        <td>${formatDate(h.date)}</td>
        <td>${escHtml(h.diagnosis ?? "—")}</td>
        <td>${escHtml(h.prescription ?? "—")}</td>
        <td>${escHtml(h.doctor ?? "—")}</td>
      </tr>`
    )
    .join("");

  panel.innerHTML = `
    <div class="row g-4">
      <div class="col-lg-5">
        <div class="card border-0 shadow-sm mb-4">
          <div class="card-header bg-info text-white fw-semibold d-flex justify-content-between align-items-center">
            <span><i class="bi bi-person-vcard me-2"></i>Patient Demographics</span>
            ${patient.token_number ? `<span class="badge bg-white text-info">#${escHtml(String(patient.token_number))}</span>` : ""}
          </div>
          <div class="card-body">
            <dl class="row mb-0 small">
              <dt class="col-5 text-muted">Full Name</dt>
              <dd class="col-7 fw-semibold">${escHtml(patient.name ?? "—")}</dd>
              <dt class="col-5 text-muted">Age / Gender</dt>
              <dd class="col-7">${escHtml(String(patient.age ?? "—"))} / ${escHtml(patient.gender ?? "—")}</dd>
              <dt class="col-5 text-muted">Blood Group</dt>
              <dd class="col-7"><span class="badge bg-danger">${escHtml(patient.blood_group ?? "—")}</span></dd>
              <dt class="col-5 text-muted">Phone</dt>
              <dd class="col-7">${escHtml(patient.phone ?? "—")}</dd>
              <dt class="col-5 text-muted">Allergies</dt>
              <dd class="col-7 text-danger fw-semibold">${escHtml(patient.allergies ?? "None reported")}</dd>
              <dt class="col-5 text-muted">Medical History</dt>
              <dd class="col-7">${escHtml(patient.medical_history ?? "—")}</dd>
              <dt class="col-5 text-muted">Chief Symptoms</dt>
              <dd class="col-7">${escHtml(patient.symptoms ?? "—")}</dd>
            </dl>
          </div>
        </div>

        <div class="card border-0 shadow-sm">
          <div class="card-header bg-light fw-semibold">
            <i class="bi bi-clock-history me-2 text-secondary"></i>Past Visit History
          </div>
          <div class="card-body p-0">
            ${
              historyRows
                ? `<div class="table-responsive">
                    <table class="table table-hover table-sm mb-0">
                      <thead class="table-light">
                        <tr><th>Date</th><th>Diagnosis</th><th>Medicines</th><th>Doctor</th></tr>
                      </thead>
                      <tbody>${historyRows}</tbody>
                    </table>
                  </div>`
                : `<p class="text-muted text-center py-3 mb-0 small">No previous prescriptions.</p>`
            }
          </div>
        </div>
      </div>

      <div class="col-lg-7">
        <div class="card border-0 shadow-sm">
          <div class="card-header bg-primary text-white fw-semibold d-flex justify-content-between align-items-center">
            <span><i class="bi bi-capsule me-2"></i>E-Prescription Form</span>
            <button type="button" class="btn btn-sm btn-outline-light"
                    onclick="document.getElementById('patient-detail-panel').classList.add('d-none')">
              Close
            </button>
          </div>
          <div class="card-body">
            <form id="prescription-form" novalidate>
              <input type="hidden" id="rx-patient-id" value="${escHtml(String(patient.patient_id))}" />
              <input type="hidden" id="rx-appointment-id" value="${escHtml(String(patient.appointment_id ?? ""))}" />

              <div class="mb-3">
                <label class="form-label fw-semibold">Diagnosis <span class="text-danger">*</span></label>
                <textarea id="rx-diagnosis" class="form-control" rows="2" placeholder="Enter primary diagnosis…" required></textarea>
              </div>

              <label class="form-label fw-semibold">Prescribed Medicines</label>
              <div id="medicines-container"></div>
              <button type="button" id="btn-add-medicine" class="btn btn-outline-info btn-sm mt-2" onclick="addMedicineRow()">
                <i class="bi bi-plus-circle me-1"></i>Add Medicine
              </button>

              <hr class="my-3" />

              <div class="row g-3 mb-3">
                <div class="col-md-7">
                  <label class="form-label fw-semibold">Lab Tests Recommended</label>
                  <input type="text" id="rx-lab-tests" class="form-control" placeholder="e.g. CBC, ECG, Lipid Profile (comma-separated)" />
                </div>
                <div class="col-md-5">
                  <label class="form-label fw-semibold">Follow-up Date</label>
                  <input type="date" id="rx-followup" class="form-control" min="${todayISO()}" />
                </div>
              </div>

              <div class="mb-3">
                <label class="form-label fw-semibold">Clinical Notes / Advice</label>
                <textarea id="rx-notes" class="form-control" rows="2" placeholder="Diet, rest, precautions…"></textarea>
              </div>

              <div class="d-flex gap-2">
                <button type="submit" class="btn btn-primary">
                  <i class="bi bi-check2-circle me-1"></i>Save Prescription &amp; Complete
                </button>
              </div>
            </form>

            <div id="pdf-download-area" class="mt-3 d-none">
              <div class="alert alert-success d-flex align-items-center justify-content-between mb-0">
                <span><i class="bi bi-file-earmark-check-fill me-2"></i>Prescription saved &amp; consultation completed!</span>
                <button id="btn-download-pdf" class="btn btn-sm btn-success">
                  <i class="bi bi-download me-1"></i>Download PDF
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>`;

  document.getElementById("prescription-form")?.addEventListener("submit", (e) => {
    e.preventDefault();
    savePrescription();
  });

  addMedicineRow();
}

let _medRowCounter = 0;

function addMedicineRow() {
  const container = document.getElementById("medicines-container");
  if (!container) return;

  const row = document.createElement("div");
  row.className = "medicine-row row g-2 mb-2 align-items-end";
  row.dataset.id = String(++_medRowCounter);

  row.innerHTML = `
    <div class="col-sm-4">
      <label class="form-label small text-muted mb-1">Medicine Name</label>
      <input type="text" class="form-control form-control-sm med-name" placeholder="e.g. Paracetamol 500mg" required />
    </div>
    <div class="col-sm-2">
      <label class="form-label small text-muted mb-1">Dosage</label>
      <input type="text" class="form-control form-control-sm med-dosage" placeholder="1 tab" />
    </div>
    <div class="col-sm-3">
      <label class="form-label small text-muted mb-1">Frequency</label>
      <select class="form-select form-select-sm med-frequency">
        <option value="Once daily">Once daily</option>
        <option value="Twice daily" selected>Twice daily</option>
        <option value="Thrice daily">Thrice daily</option>
        <option value="SOS">SOS (As needed)</option>
      </select>
    </div>
    <div class="col-sm-2">
      <label class="form-label small text-muted mb-1">Duration</label>
      <input type="text" class="form-control form-control-sm med-duration" placeholder="5 days" />
    </div>
    <div class="col-sm-1 text-end">
      <button type="button" class="btn btn-outline-danger btn-sm w-100" title="Remove" onclick="removeMedicineRow(this)">
        <i class="bi bi-trash3"></i>
      </button>
    </div>`;

  container.appendChild(row);
}

function removeMedicineRow(btn) {
  const container = document.getElementById("medicines-container");
  if (!container) return;
  if (container.querySelectorAll(".medicine-row").length <= 1) {
    showToast("At least one medicine row is required.", "warning");
    return;
  }
  btn.closest(".medicine-row")?.remove();
}

function collectMedicines() {
  return Array.from(document.querySelectorAll("#medicines-container .medicine-row")).map((row) => ({
    name: row.querySelector(".med-name")?.value.trim() ?? "",
    dosage: row.querySelector(".med-dosage")?.value.trim() ?? "",
    frequency: row.querySelector(".med-frequency")?.value ?? "",
    duration: row.querySelector(".med-duration")?.value.trim() ?? "",
  }));
}

async function savePrescription() {
  const patientId = Number(document.getElementById("rx-patient-id")?.value);
  const appointmentId = Number(document.getElementById("rx-appointment-id")?.value);
  const diagnosis = document.getElementById("rx-diagnosis")?.value.trim();
  const labTests = document.getElementById("rx-lab-tests")?.value.trim() || null;
  const notes = document.getElementById("rx-notes")?.value.trim() || null;
  const followUpDate = document.getElementById("rx-followup")?.value || null;
  const medicines = collectMedicines();

  if (!appointmentId) {
    showToast("No active appointment selected.", "warning");
    return;
  }
  if (!diagnosis) {
    showToast("Diagnosis is required.", "warning");
    return;
  }
  if (!medicines.length || medicines.some((m) => !m.name)) {
    showToast("Each medicine must have a name.", "warning");
    return;
  }

  const payload = {
    appointment_id: appointmentId,
    patient_id: patientId,
    diagnosis,
    medicines_json: JSON.stringify(medicines),
    lab_tests_recommended: labTests,
    follow_up_date: followUpDate,
    notes,
  };

  const submitBtn = document.querySelector("#prescription-form [type='submit']");
  setBtnLoading(submitBtn, true, "Saving…");

  try {
    const res = await fetch(`${API_BASE}/api/doctor/prescription`, {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify(payload),
    });
    if (!res.ok) await handleApiError(res);

    const data = await res.json();
    const prescriptionId = data.prescription_id ?? data.id;
    showToast("Prescription saved successfully!", "success");
    revealPDFDownload(prescriptionId);
    loadQueue();
  } catch (err) {
    showToast("Failed to save prescription: " + err.message, "danger");
  } finally {
    setBtnLoading(submitBtn, false, '<i class="bi bi-check2-circle me-1"></i>Save Prescription & Complete');
  }
}

function revealPDFDownload(prescriptionId) {
  const area = document.getElementById("pdf-download-area");
  if (!area) return;
  area.classList.remove("d-none");

  const btn = document.getElementById("btn-download-pdf");
  if (btn) {
    const fresh = btn.cloneNode(true);
    btn.parentNode.replaceChild(fresh, btn);
    fresh.addEventListener("click", () => downloadPrescriptionPDF(prescriptionId));
  }
}

async function downloadPrescriptionPDF(prescriptionId) {
  if (!prescriptionId) return;
  try {
    const res = await fetch(`${API_BASE}/api/doctor/prescription/${prescriptionId}/pdf`, {
      headers: { Authorization: `Bearer ${localStorage.getItem(TOKEN_KEY)}` },
    });
    if (!res.ok) await handleApiError(res);

    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `prescription_${prescriptionId}.pdf`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
    showToast("PDF downloaded.", "success");
  } catch (err) {
    showToast("PDF download failed: " + err.message, "danger");
  }
}

async function loadDoctorProfile() {
  const body = document.getElementById("doctor-profile-body");
  if (!body) return;
  try {
    const res = await fetch(`${API_BASE}/api/doctor/my-profile`, { headers: authHeaders() });
    if (!res.ok) await handleApiError(res);
    const p = await res.json();
    body.innerHTML = `
      <dl class="row mb-0">
        <dt class="col-sm-4 text-muted">Full Name</dt>
        <dd class="col-sm-8 fw-semibold">${escHtml(p.full_name)}</dd>
        <dt class="col-sm-4 text-muted">Department</dt>
        <dd class="col-sm-8"><span class="badge bg-info text-white">${escHtml(p.department || "—")}</span></dd>
        <dt class="col-sm-4 text-muted">Specialization</dt>
        <dd class="col-sm-8">${escHtml(p.specialization || "—")}</dd>
        <dt class="col-sm-4 text-muted">Qualification</dt>
        <dd class="col-sm-8">${escHtml(p.qualification || "—")}</dd>
        <dt class="col-sm-4 text-muted">Available Days</dt>
        <dd class="col-sm-8">${escHtml(p.available_days || "—")}</dd>
        <dt class="col-sm-4 text-muted">Slot Duration</dt>
        <dd class="col-sm-8">${escHtml(String(p.slot_duration_mins || 15))} mins</dd>
        <dt class="col-sm-4 text-muted">Consultation Fee</dt>
        <dd class="col-sm-8 fw-semibold text-success">₹${escHtml(String(p.base_consultation_fee || 0))}</dd>
        <dt class="col-sm-4 text-muted">Email</dt>
        <dd class="col-sm-8">${escHtml(p.email || "—")}</dd>
      </dl>`;
  } catch (err) {
    body.innerHTML = `<div class="alert alert-danger">${escHtml(err.message)}</div>`;
  }
}

async function handleApiError(response) {
  let message = `HTTP ${response.status}`;
  try {
    const body = await response.json();
    message = body.detail ?? body.message ?? message;
  } catch (_) {}
  if (response.status === 401) {
    showToast("Session expired. Please log in again.", "warning");
    setTimeout(logout, 1200);
  }
  throw new Error(message);
}

function escHtml(str) {
  const map = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return String(str ?? "").replace(/[&<>"']/g, (c) => map[c]);
}

function todayISO() {
  return new Date().toISOString().split("T")[0];
}

function setBtnLoading(btn, loading, label = "") {
  if (!btn) return;
  btn.disabled = loading;
  btn.innerHTML = loading
    ? `<span class="spinner-border spinner-border-sm me-1"></span>${label}`
    : label;
}

function showToast(message, type = "info") {
  showAlert(message, type);
}

window.loadQueue = loadQueue;
window.openPatient = openPatient;
window.addMedicineRow = addMedicineRow;
window.removeMedicineRow = removeMedicineRow;
window.downloadPrescriptionPDF = downloadPrescriptionPDF;
