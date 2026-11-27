/**
 * MediFlow AI — Patient Care Portal JavaScript
 * Drives patient.html using /api/patient/* & /api/ml/* endpoints and api.js helpers.
 */

"use strict";

function authHeaders(json = true) {
  const headers = { Authorization: `Bearer ${getToken()}` };
  if (json) headers["Content-Type"] = "application/json";
  return headers;
}

async function apiFetch(url, options = {}) {
  const response = await fetch(`${API_BASE}${url}`, options);
  if (response.status === 401) {
    showToast("Session expired. Please log in again.", "danger");
    setTimeout(() => logout(), 1200);
    throw new Error("Unauthorized");
  }
  if (!response.ok) {
    let errMsg = `HTTP ${response.status}`;
    try {
      const errData = await response.json();
      errMsg = errData.detail || errData.message || errMsg;
    } catch (_) {}
    throw new Error(errMsg);
  }
  if (response.status === 204) return null;
  return response.json();
}

function showToast(message, type = "info") {
  showAlert(message, type);
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function statusBadge(status) {
  const map = {
    waiting: "badge-waiting",
    "in-consultation": "badge-in-consultation",
    completed: "badge-completed",
    cancelled: "badge-cancelled",
    paid: "badge-paid",
    pending: "badge-pending",
  };
  const lc = (status || "").toLowerCase();
  const cls = map[lc] || "bg-secondary text-white";
  return `<span class="badge rounded-pill px-3 py-1 ${cls}">${escapeHtml(status || "Unknown")}</span>`;
}

function showSpinner(containerId) {
  const el = document.getElementById(containerId);
  if (el) {
    el.innerHTML = `
      <div class="d-flex justify-content-center align-items-center py-5">
        <div class="spinner-border text-info" role="status"></div>
      </div>`;
  }
}

function showEmpty(containerId, message = "No records found.") {
  const el = document.getElementById(containerId);
  if (el) {
    el.innerHTML = `
      <div class="text-center text-muted py-5">
        <i class="bi bi-inbox fs-1 d-block mb-2"></i>
        <span>${escapeHtml(message)}</span>
      </div>`;
  }
}

async function loadDashboard() {
  const user = getUser();
  const name = user?.full_name || localStorage.getItem("hms_user_name") || "Patient";
  const nameEl = document.getElementById("patient-name");
  const sideEl = document.getElementById("sidebar-patient-name");
  if (nameEl) nameEl.textContent = name;
  if (sideEl) sideEl.textContent = name;

  await Promise.allSettled([loadUpcomingAppointments(), loadProfileSummary()]);
}

async function loadUpcomingAppointments() {
  const container = document.getElementById("upcoming-appointments");
  if (!container) return;
  showSpinner("upcoming-appointments");

  try {
    const appointments = await apiFetch("/api/patient/appointments", { headers: authHeaders(false) });
    const upcoming = (appointments || [])
      .filter((a) => ["waiting", "in-consultation"].includes((a.status || "").toLowerCase()))
      .slice(0, 5);

    if (upcoming.length === 0) {
      showEmpty("upcoming-appointments", "No upcoming appointments.");
      return;
    }

    container.innerHTML = upcoming
      .map(
        (appt) => `
      <div class="d-flex align-items-center justify-content-between border-bottom py-2 px-1">
        <div>
          <div class="fw-semibold text-dark">${escapeHtml(appt.doctor_name || "Doctor")}</div>
          <div class="small text-muted">${escapeHtml(appt.department || "")} &bull; ${formatDate(appt.appointment_date)} (${escapeHtml(appt.time_slot || "")})</div>
          <div class="small text-info mt-1"><i class="bi bi-ticket-perforated me-1"></i>Token #${escapeHtml(String(appt.token_number ?? "—"))}</div>
        </div>
        <div class="d-flex flex-column align-items-end gap-1">
          ${statusBadge(appt.status)}
          <span class="small text-muted">~${escapeHtml(String(appt.estimated_wait ?? 0))} min wait</span>
        </div>
      </div>`
      )
      .join("");
  } catch (err) {
    container.innerHTML = `<div class="text-danger small p-3">${escapeHtml(err.message)}</div>`;
  }
}

async function loadProfileSummary() {
  try {
    const profile = await apiFetch("/api/patient/profile", { headers: authHeaders(false) });
    const bloodEl = document.getElementById("dashboard-blood-group");
    const ageEl = document.getElementById("dashboard-age");
    const allerEl = document.getElementById("dashboard-allergies");

    if (bloodEl) bloodEl.textContent = profile.blood_group || "—";
    if (ageEl) ageEl.textContent = profile.age ? `${profile.age} yrs` : "—";
    if (allerEl) allerEl.textContent = profile.allergies || "None listed";
  } catch (_) {}
}

async function checkSymptoms() {
  const symptomsInput = document.getElementById("symptoms-input");
  const resultContainer = document.getElementById("symptom-result");
  if (!symptomsInput || !resultContainer) return;

  const symptoms = symptomsInput.value.trim();
  if (!symptoms) {
    showToast("Please describe your symptoms before checking.", "warning");
    symptomsInput.focus();
    return;
  }

  const btn = document.getElementById("btn-check-symptoms");
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Analyzing…`;
  }
  resultContainer.innerHTML = "";

  try {
    const result = await apiFetch("/api/ml/predict-department", {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify({ symptoms }),
    });

    const dept = result.department || "General Medicine";
    const confidence = Number(result.confidence || 0);
    const pct = Math.min(100, Math.round(confidence * (confidence > 1 ? 1 : 100)));

    let confLabel = "Low";
    let confColor = "danger";
    if (pct >= 70) { confLabel = "High"; confColor = "success"; }
    else if (pct >= 40) { confLabel = "Moderate"; confColor = "warning"; }

    const topScores = Object.entries(result.all_scores || {})
      .sort((a, b) => b[1] - a[1])
      .slice(0, 3);

    resultContainer.innerHTML = `
      <div class="ai-result-card p-4 mt-4" id="symptom-result-card">
        <div class="d-flex align-items-center gap-3 mb-3">
          <div class="rounded-circle bg-info bg-opacity-10 p-3">
            <i class="bi bi-hospital fs-3 text-info"></i>
          </div>
          <div>
            <h6 class="mb-0 text-muted small">AI Recommended Department</h6>
            <h4 class="mb-0 fw-bold text-dark">${escapeHtml(dept)}</h4>
          </div>
        </div>

        <div class="mb-3">
          <div class="d-flex justify-content-between mb-1">
            <span class="small text-muted">Confidence Score</span>
            <span class="small fw-semibold text-${confColor}">${pct}% — ${confLabel}</span>
          </div>
          <div class="progress" style="height:10px;">
            <div class="progress-bar bg-${confColor}" role="progressbar" style="width:${pct}%"></div>
          </div>
        </div>

        ${
          topScores.length
            ? `<div class="mb-3">
                <span class="small text-muted d-block mb-1">Department Probabilities:</span>
                ${topScores
                  .map(
                    ([d, s]) =>
                      `<span class="badge bg-light text-dark border me-1 mb-1">${escapeHtml(d)}: ${Math.round(s * 100)}%</span>`
                  )
                  .join("")}
              </div>`
            : ""
        }

        <button class="btn btn-primary w-100 fw-semibold" onclick="prefillBooking('${escapeHtml(dept)}')">
          <i class="bi bi-calendar-plus me-2"></i>Book with ${escapeHtml(dept)}
        </button>
      </div>`;
  } catch (err) {
    resultContainer.innerHTML = `<div class="alert alert-danger mt-3">${escapeHtml(err.message)}</div>`;
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = `<i class="bi bi-search me-2"></i>Check Symptoms`;
    }
  }
}

async function prefillBooking(deptName) {
  const bookingTabBtn = document.getElementById("booking-tab");
  if (bookingTabBtn) bookingTabBtn.click();

  await loadDepartments();
  const deptSelect = document.getElementById("appointment-department");
  if (!deptSelect) return;

  for (const opt of deptSelect.options) {
    if (opt.text.toLowerCase().includes(deptName.toLowerCase())) {
      opt.selected = true;
      deptSelect.dispatchEvent(new Event("change"));
      break;
    }
  }

  const symptoms = document.getElementById("symptoms-input")?.value.trim();
  const reasonEl = document.getElementById("appointment-reason");
  if (symptoms && reasonEl && !reasonEl.value) {
    reasonEl.value = symptoms;
  }

  showToast(`Department pre-filled: ${deptName}`, "info");
}

async function loadDepartments() {
  const select = document.getElementById("appointment-department");
  if (!select) return;
  if (select.options.length > 1) return;

  try {
    const departments = await apiFetch("/api/patient/departments", { headers: authHeaders(false) });
    select.innerHTML = `<option value="" disabled selected>— Select Department —</option>`;
    departments.forEach((dept) => {
      const opt = document.createElement("option");
      opt.value = dept.id;
      opt.textContent = `${dept.name} (₹${dept.base_consultation_fee})`;
      select.appendChild(opt);
    });
  } catch (err) {
    showToast(`Failed to load departments: ${err.message}`, "danger");
  }
}

async function onDeptChange() {
  const deptSelect = document.getElementById("appointment-department");
  const doctorSelect = document.getElementById("appointment-doctor");
  if (!deptSelect || !doctorSelect || !deptSelect.value) return;

  doctorSelect.innerHTML = `<option disabled selected>Loading doctors…</option>`;
  doctorSelect.disabled = true;

  try {
    const doctors = await apiFetch(`/api/patient/doctors?department_id=${encodeURIComponent(deptSelect.value)}`, {
      headers: authHeaders(false),
    });

    if (!doctors.length) {
      doctorSelect.innerHTML = `<option disabled selected>No doctors available in this department</option>`;
      return;
    }

    doctorSelect.innerHTML = `<option value="" disabled selected>— Select Doctor —</option>`;
    doctors.forEach((doc) => {
      const opt = document.createElement("option");
      opt.value = doc.id;
      opt.textContent = `${doc.name}${doc.specialization ? " — " + doc.specialization : ""}`;
      doctorSelect.appendChild(opt);
    });
  } catch (err) {
    doctorSelect.innerHTML = `<option disabled selected>Error loading doctors</option>`;
    showToast(`Failed to load doctors: ${err.message}`, "danger");
  } finally {
    doctorSelect.disabled = false;
  }
}

async function bookAppointment() {
  const deptSelect = document.getElementById("appointment-department");
  const doctorSelect = document.getElementById("appointment-doctor");
  const dateInput = document.getElementById("appointment-date");
  const timeInput = document.getElementById("appointment-time");
  const reasonInput = document.getElementById("appointment-reason");
  const tokenCard = document.getElementById("token-card");

  if (!deptSelect?.value) { showToast("Please select a department.", "warning"); return; }
  if (!doctorSelect?.value) { showToast("Please select a doctor.", "warning"); return; }
  if (!dateInput?.value) { showToast("Please choose an appointment date.", "warning"); return; }

  const payload = {
    doctor_id: parseInt(doctorSelect.value, 10),
    appointment_date: dateInput.value,
    time_slot: timeInput?.value || "09:00 AM",
    symptoms: reasonInput?.value?.trim() || "General Consultation",
  };

  const btn = document.getElementById("btn-book-appointment");
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Booking…`;
  }

  try {
    const result = await apiFetch("/api/patient/appointment", {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify(payload),
    });

    const tokenNum = result.token_number ?? "—";
    const waitTime = result.estimated_wait ?? result.estimated_wait_minutes ?? 0;

    if (tokenCard) {
      tokenCard.innerHTML = `
        <div class="hms-card p-4 text-center fade-in-section" style="border-top: 4px solid #0D9488;">
          <div class="text-info mb-2"><i class="bi bi-ticket-perforated-fill fs-1"></i></div>
          <h2 class="display-4 fw-bold text-dark mb-0">Token #${escapeHtml(String(tokenNum))}</h2>
          <p class="text-muted mb-3">OP Appointment Confirmed</p>
          <hr />
          <div class="row g-2 text-start small">
            <div class="col-6">
              <span class="text-muted d-block">Doctor</span>
              <span class="fw-semibold">${escapeHtml(result.doctor_name || "")}</span>
            </div>
            <div class="col-6">
              <span class="text-muted d-block">Department</span>
              <span class="fw-semibold">${escapeHtml(result.department_name || "")}</span>
            </div>
            <div class="col-6">
              <span class="text-muted d-block">Date &amp; Slot</span>
              <span class="fw-semibold">${formatDate(result.appointment_date)} • ${escapeHtml(result.time_slot)}</span>
            </div>
            <div class="col-6">
              <span class="text-muted d-block">Est. Wait Time</span>
              <span class="fw-bold text-info">${escapeHtml(String(waitTime))} mins</span>
            </div>
          </div>
        </div>`;
    }

    showToast(`Appointment booked! Token #${tokenNum}`, "success");
    document.getElementById("booking-form")?.reset();
    if (dateInput) dateInput.value = new Date().toISOString().split("T")[0];
    loadUpcomingAppointments();
  } catch (err) {
    showToast(`Booking failed: ${err.message}`, "danger");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = `<i class="bi bi-calendar-check me-2"></i>Book Appointment`;
    }
  }
}

async function loadAppointments() {
  const wrapper = document.getElementById("appointments-container");
  if (!wrapper) return;
  showSpinner("appointments-container");

  try {
    const appointments = await apiFetch("/api/patient/appointments", { headers: authHeaders(false) });

    if (!appointments.length) {
      showEmpty("appointments-container", "You have no appointments yet.");
      return;
    }

    wrapper.innerHTML = `
      <div class="table-responsive">
        <table class="table table-hover align-middle mb-0">
          <thead class="table-light">
            <tr>
              <th>Token</th>
              <th>Doctor</th>
              <th>Department</th>
              <th>Date &amp; Slot</th>
              <th>Est. Wait</th>
              <th>Status</th>
              <th class="text-center">Actions</th>
            </tr>
          </thead>
          <tbody>
            ${appointments
              .map(
                (appt) => `
              <tr>
                <td><span class="badge bg-info bg-opacity-15 text-info border border-info">#${escapeHtml(String(appt.token_number ?? "—"))}</span></td>
                <td class="fw-semibold">${escapeHtml(appt.doctor_name || "—")}</td>
                <td class="small text-muted">${escapeHtml(appt.department || "—")}</td>
                <td class="small">${formatDate(appt.appointment_date)} <br/><span class="text-muted">${escapeHtml(appt.time_slot || "")}</span></td>
                <td>
                  ${
                    appt.status === "Waiting"
                      ? `<a href="#" class="text-decoration-none text-info small" onclick="showWaitModal(${appt.id}); return false;">
                           <i class="bi bi-clock me-1"></i>~${escapeHtml(String(appt.estimated_wait ?? 0))} min
                         </a>`
                      : "<span class='text-muted small'>—</span>"
                  }
                </td>
                <td>${statusBadge(appt.status)}</td>
                <td class="text-center">
                  ${
                    appt.status === "Waiting"
                      ? `<button class="btn btn-sm btn-outline-danger" onclick="cancelAppointment(${appt.id})">
                           <i class="bi bi-x-circle me-1"></i>Cancel
                         </button>`
                      : "<span class='text-muted small'>—</span>"
                  }
                </td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>`;
  } catch (err) {
    wrapper.innerHTML = `<div class="alert alert-danger m-3">${escapeHtml(err.message)}</div>`;
  }
}

async function cancelAppointment(appointmentId) {
  if (!confirm("Are you sure you want to cancel this appointment?")) return;
  try {
    await apiFetch(`/api/patient/appointment/${appointmentId}/cancel`, {
      method: "PATCH",
      headers: authHeaders(),
    });
    showToast("Appointment cancelled successfully.", "success");
    loadAppointments();
  } catch (err) {
    showToast(`Failed to cancel: ${err.message}`, "danger");
  }
}

async function showWaitModal(appointmentId) {
  try {
    const data = await apiFetch(`/api/patient/appointment/${appointmentId}/estimated-wait`, {
      headers: authHeaders(false),
    });
    showToast(
      `Queue Position: #${data.position_in_queue} • Estimated wait: ${data.estimated_wait_minutes} minutes`,
      "info"
    );
  } catch (err) {
    showToast(`Could not fetch wait info: ${err.message}`, "warning");
  }
}

async function loadPrescriptions() {
  const container = document.getElementById("prescriptions-container");
  if (!container) return;
  showSpinner("prescriptions-container");

  try {
    const prescriptions = await apiFetch("/api/patient/prescriptions", { headers: authHeaders(false) });

    if (!prescriptions.length) {
      showEmpty("prescriptions-container", "No prescriptions found.");
      return;
    }

    container.innerHTML = prescriptions
      .map(
        (rx) => `
      <div class="hms-card p-4 mb-3">
        <div class="d-flex justify-content-between align-items-start flex-wrap gap-2">
          <div>
            <h6 class="fw-bold mb-1 text-dark">
              <i class="bi bi-file-medical text-info me-2"></i>Prescription #${escapeHtml(String(rx.id))}
            </h6>
            <div class="small text-muted">
              <span><i class="bi bi-person-badge me-1"></i>${escapeHtml(rx.doctor_name || "Doctor")}</span>
              <span class="ms-3"><i class="bi bi-calendar3 me-1"></i>${formatDate(rx.created_at)}</span>
            </div>
            <div class="mt-2 small"><strong>Diagnosis:</strong> ${escapeHtml(rx.diagnosis || "—")}</div>
          </div>
          <button class="btn btn-sm btn-outline-info" onclick="downloadPrescriptionPDF(${rx.id}, this)">
            <i class="bi bi-download me-1"></i>Download PDF
          </button>
        </div>

        ${
          rx.medications && rx.medications.length
            ? `<div class="mt-3">
                <div class="small fw-semibold text-muted mb-1">Prescribed Medicines</div>
                <ul class="list-group list-group-flush">
                  ${rx.medications
                    .map(
                      (med) => `
                    <li class="list-group-item px-0 py-1 border-0 d-flex justify-content-between small">
                      <span class="fw-semibold">${escapeHtml(med.name || med)}</span>
                      <span class="text-muted">${escapeHtml(med.dosage || "")} &bull; ${escapeHtml(med.frequency || "")} &bull; ${escapeHtml(med.duration || "")}</span>
                    </li>`
                    )
                    .join("")}
                </ul>
              </div>`
            : ""
        }

        ${rx.notes ? `<div class="mt-2 small text-muted"><i class="bi bi-chat-left-text me-1"></i>${escapeHtml(rx.notes)}</div>` : ""}
      </div>`
      )
      .join("");
  } catch (err) {
    container.innerHTML = `<div class="alert alert-danger">${escapeHtml(err.message)}</div>`;
  }
}

async function downloadPrescriptionPDF(id, btn = null) {
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner-border spinner-border-sm me-1"></span>Downloading…`;
  }
  try {
    const response = await fetch(`${API_BASE}/api/patient/prescription/${id}/pdf`, {
      headers: { Authorization: `Bearer ${getToken()}` },
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `prescription_${id}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast("Prescription PDF downloaded.", "success");
  } catch (err) {
    showToast(`Download failed: ${err.message}`, "danger");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = `<i class="bi bi-download me-1"></i>Download PDF`;
    }
  }
}

async function loadBills() {
  const container = document.getElementById("bills-container");
  if (!container) return;
  showSpinner("bills-container");

  try {
    const bills = await apiFetch("/api/patient/bills", { headers: authHeaders(false) });

    if (!bills.length) {
      showEmpty("bills-container", "No billing records found.");
      return;
    }

    container.innerHTML = bills
      .map(
        (bill) => `
      <div class="hms-card p-4 mb-3">
        <div class="d-flex justify-content-between align-items-start flex-wrap gap-2">
          <div>
            <h6 class="fw-bold mb-1 text-dark">
              <i class="bi bi-receipt text-primary me-2"></i>Bill #${escapeHtml(String(bill.id))}
            </h6>
            <div class="small text-muted">
              <i class="bi bi-calendar3 me-1"></i>${formatDate(bill.created_at)}
              &bull; Mode: <strong>${escapeHtml(bill.payment_mode || "Cash")}</strong>
            </div>
          </div>
          <div class="d-flex gap-2 align-items-center">
            ${statusBadge(bill.payment_status)}
            <button class="btn btn-sm btn-outline-primary" onclick="downloadBillPDF(${bill.id}, this)">
              <i class="bi bi-download me-1"></i>Download PDF
            </button>
          </div>
        </div>

        <div class="row g-2 mt-3 text-center bg-light rounded p-2">
          <div class="col-3">
            <div class="small text-muted">Consult Fee</div>
            <div class="fw-semibold">${formatCurrency(bill.consultation_fee)}</div>
          </div>
          <div class="col-3">
            <div class="small text-muted">Lab + Misc</div>
            <div class="fw-semibold">${formatCurrency((bill.lab_charges || 0) + (bill.room_or_misc_charges || 0))}</div>
          </div>
          <div class="col-3">
            <div class="small text-muted">GST (18%)</div>
            <div class="fw-semibold">${formatCurrency(bill.gst_amount)}</div>
          </div>
          <div class="col-3">
            <div class="small text-muted">Total</div>
            <div class="fw-bold text-success">${formatCurrency(bill.total_amount)}</div>
          </div>
        </div>
      </div>`
      )
      .join("");
  } catch (err) {
    container.innerHTML = `<div class="alert alert-danger">${escapeHtml(err.message)}</div>`;
  }
}

async function downloadBillPDF(id, btn = null) {
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner-border spinner-border-sm me-1"></span>Downloading…`;
  }
  try {
    const response = await fetch(`${API_BASE}/api/patient/bill/${id}/pdf`, {
      headers: { Authorization: `Bearer ${getToken()}` },
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `bill_${id}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast("Bill receipt PDF downloaded.", "success");
  } catch (err) {
    showToast(`Download failed: ${err.message}`, "danger");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = `<i class="bi bi-download me-1"></i>Download PDF`;
    }
  }
}

async function loadProfile() {
  const form = document.getElementById("profile-form");
  if (!form) return;

  try {
    const profile = await apiFetch("/api/patient/profile", { headers: authHeaders(false) });
    document.getElementById("profile-full-name").value = profile.full_name || "";
    document.getElementById("profile-email").value = profile.email || "";
    document.getElementById("profile-phone").value = profile.phone || "";
    document.getElementById("profile-age").value = profile.age ?? "";
    document.getElementById("profile-gender").value = profile.gender || "";
    document.getElementById("profile-blood-group").value = profile.blood_group || "";
    document.getElementById("profile-allergies").value = profile.allergies || "";
    document.getElementById("profile-medical-history").value = profile.medical_history || "";
  } catch (err) {
    showToast(`Failed to load profile: ${err.message}`, "danger");
  }
}

async function saveProfile() {
  const payload = {
    full_name: document.getElementById("profile-full-name")?.value.trim() || undefined,
    phone: document.getElementById("profile-phone")?.value.trim() || undefined,
    age: document.getElementById("profile-age")?.value ? parseInt(document.getElementById("profile-age").value, 10) : undefined,
    gender: document.getElementById("profile-gender")?.value || undefined,
    blood_group: document.getElementById("profile-blood-group")?.value || undefined,
    allergies: document.getElementById("profile-allergies")?.value.trim() || undefined,
    medical_history: document.getElementById("profile-medical-history")?.value.trim() || undefined,
  };

  Object.keys(payload).forEach((k) => payload[k] === undefined && delete payload[k]);

  const btn = document.getElementById("btn-save-profile");
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Saving…`;
  }

  try {
    await apiFetch("/api/patient/profile", {
      method: "PUT",
      headers: authHeaders(),
      body: JSON.stringify(payload),
    });
    showToast("Profile updated successfully!", "success");
    loadProfileSummary();
  } catch (err) {
    showToast(`Failed to save profile: ${err.message}`, "danger");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = `<i class="bi bi-floppy me-2"></i>Save Changes`;
    }
  }
}

function showSection(sectionId) {
  document.querySelectorAll(".hms-section").forEach((el) => el.classList.add("d-none"));
  document.getElementById(sectionId)?.classList.remove("d-none");

  const loaders = {
    "section-dashboard": loadDashboard,
    "section-appointments": loadAppointments,
    "section-prescriptions": loadPrescriptions,
    "section-bills": loadBills,
    "section-profile": loadProfile,
    "section-booking": loadDepartments,
  };
  if (loaders[sectionId]) loaders[sectionId]();
}

document.addEventListener("DOMContentLoaded", () => {
  checkAuth("patient");
  loadDashboard();

  document.getElementById("appointment-department")?.addEventListener("change", onDeptChange);

  document.getElementById("booking-form")?.addEventListener("submit", (e) => {
    e.preventDefault();
    bookAppointment();
  });

  document.getElementById("profile-form")?.addEventListener("submit", (e) => {
    e.preventDefault();
    saveProfile();
  });

  document.getElementById("symptom-form")?.addEventListener("submit", (e) => {
    e.preventDefault();
    checkSymptoms();
  });

  document.querySelectorAll("[data-section]").forEach((link) => {
    link.addEventListener("click", (e) => {
      e.preventDefault();
      const section = link.getAttribute("data-section");
      showSection(`section-${section}`);
      document.querySelectorAll("[data-section]").forEach((l) => l.classList.remove("active"));
      link.classList.add("active");
    });
  });

  const dateInput = document.getElementById("appointment-date");
  if (dateInput) {
    const today = new Date().toISOString().split("T")[0];
    dateInput.min = today;
    dateInput.value = today;
  }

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

window.checkSymptoms = checkSymptoms;
window.prefillBooking = prefillBooking;
window.loadDepartments = loadDepartments;
window.onDeptChange = onDeptChange;
window.bookAppointment = bookAppointment;
window.loadAppointments = loadAppointments;
window.cancelAppointment = cancelAppointment;
window.showWaitModal = showWaitModal;
window.loadPrescriptions = loadPrescriptions;
window.downloadPrescriptionPDF = downloadPrescriptionPDF;
window.loadBills = loadBills;
window.downloadBillPDF = downloadBillPDF;
window.loadProfile = loadProfile;
window.saveProfile = saveProfile;
window.showSection = showSection;
