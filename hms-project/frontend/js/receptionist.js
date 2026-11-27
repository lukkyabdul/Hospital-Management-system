/**
 * HMS — Receptionist Module
 * Drives receptionist.html using /api/receptionist/* endpoints and api.js helpers.
 */

"use strict";

const QUEUE_REFRESH_S = 15;
const GST_RATE = 0.18;

let queueRefreshTimer = null;
let doctorsList = [];
let lastBillId = null;

const $ = (id) => document.getElementById(id);
const $$ = (sel) => document.querySelectorAll(sel);

function fmt(n) {
  return "₹" + parseFloat(n || 0).toFixed(2);
}

function todayISO() {
  return new Date().toISOString().split("T")[0];
}

function escHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function showSection(key) {
  $$(".nav-item[data-section]").forEach((b) => b.classList.remove("active"));
  document.querySelector(`.nav-item[data-section="${key}"]`)?.classList.add("active");

  $$(".page-section").forEach((s) => s.classList.remove("active"));
  $(`sec-${key}`)?.classList.add("active");

  const titles = {
    "op-queue": '<i class="bi bi-list-ol me-2 text-primary"></i>OP Queue',
    "register-patient": '<i class="bi bi-person-plus me-2 text-primary"></i>Register Patient',
    "book-appointment": '<i class="bi bi-calendar-plus me-2 text-primary"></i>Book Appointment',
    billing: '<i class="bi bi-receipt me-2 text-primary"></i>Billing',
  };
  if ($("topbar-title")) $("topbar-title").innerHTML = titles[key] || key;

  const ri = $("refresh-indicator");
  if (key === "op-queue") {
    if (ri) ri.style.display = "flex";
    startQueueRefresh();
  } else {
    if (ri) ri.style.display = "none";
    stopQueueRefresh();
  }

  if (key === "billing") {
    loadCompletedAppts();
    loadTodayCollection();
  }
}

function statusBadge(s) {
  const map = {
    Waiting: "badge-waiting",
    "In-Consultation": "badge-in-consultation",
    Completed: "badge-completed",
    Cancelled: "badge-cancelled",
  };
  return `<span class="badge-status ${map[s] || "badge-waiting"}">${escHtml(s)}</span>`;
}

function queueActionBtns(appt) {
  const id = appt.id || appt.appointment_id;
  let html = "";
  if (appt.status === "Waiting") {
    html += `<button class="btn btn-sm btn-teal me-1" onclick="callNext(${id})">
               <i class="bi bi-play-fill me-1"></i>Call
             </button>`;
  }
  if (appt.status === "In-Consultation") {
    html += `<button class="btn btn-sm btn-success me-1" onclick="markComplete(${id})">
               <i class="bi bi-check-lg me-1"></i>Complete
             </button>`;
  }
  if (["Waiting", "In-Consultation"].includes(appt.status)) {
    html += `<button class="btn btn-sm btn-outline-danger" onclick="cancelAppt(${id})">
               <i class="bi bi-x-lg"></i>
             </button>`;
  }
  return html || '<span class="text-muted" style="font-size:.75rem">—</span>';
}

async function loadQueue() {
  const docFilter = $("filter-doctor")?.value || "";
  const statusFilter = $("filter-status")?.value || "";
  const tbody = $("queue-tbody");
  if (!tbody) return;

  try {
    const params = new URLSearchParams();
    if (docFilter) params.append("doctor_id", docFilter);
    if (statusFilter) params.append("status_filter", statusFilter);
    const qs = params.toString() ? `?${params.toString()}` : "";

    const list = await apiGet(`/api/receptionist/queue${qs}`);

    $("stat-total").textContent = list.length;
    $("stat-waiting").textContent = list.filter((a) => a.status === "Waiting").length;
    $("stat-consulting").textContent = list.filter((a) => a.status === "In-Consultation").length;
    $("stat-completed").textContent = list.filter((a) => a.status === "Completed").length;
    $("queue-count").textContent = list.filter((a) => a.status === "Waiting").length;

    if (!list.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="table-loader">
        <i class="bi bi-inbox fs-3 d-block mb-2"></i>No appointments found.</td></tr>`;
      return;
    }

    tbody.innerHTML = list
      .map(
        (a) => `
      <tr>
        <td><span class="token-badge">${escHtml(a.token_number ?? "—")}</span></td>
        <td>
          <div style="font-weight:600">${escHtml(a.patient_name || "—")}</div>
          <div style="font-size:.72rem; color:var(--text-muted)">${escHtml(a.patient_phone || "")}</div>
        </td>
        <td>
          <div>${escHtml(a.doctor_name || "—")}</div>
          <div style="font-size:.72rem; color:var(--teal)">${escHtml(a.department || "")}</div>
        </td>
        <td style="max-width:160px">${escHtml(a.symptoms || "—")}</td>
        <td style="white-space:nowrap">${escHtml(a.time_slot || "—")}</td>
        <td>${statusBadge(a.status)}</td>
        <td style="text-align:center;white-space:nowrap">${queueActionBtns(a)}</td>
      </tr>`
      )
      .join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" class="table-loader text-danger">
      Failed to load queue: ${escHtml(err.message)}</td></tr>`;
  }
}

window.callNext = async function (id) {
  try {
    await apiPut(`/api/receptionist/queue/${id}/call-next`, {});
    showAlert("Patient called — In-Consultation.", "info");
    loadQueue();
  } catch (_) {}
};

window.markComplete = async function (id) {
  try {
    await apiPut(`/api/receptionist/queue/${id}/complete`, {});
    showAlert("Appointment marked as Completed.", "success");
    loadQueue();
    loadCompletedAppts();
  } catch (_) {}
};

window.cancelAppt = async function (id) {
  if (!confirm("Cancel this appointment?")) return;
  try {
    await apiPut(`/api/receptionist/queue/${id}/cancel`, {});
    showAlert("Appointment cancelled.", "warning");
    loadQueue();
  } catch (_) {}
};

function startQueueRefresh() {
  stopQueueRefresh();
  loadQueue();
  queueRefreshTimer = setInterval(loadQueue, QUEUE_REFRESH_S * 1000);
}

function stopQueueRefresh() {
  if (queueRefreshTimer) {
    clearInterval(queueRefreshTimer);
    queueRefreshTimer = null;
  }
}

function recalcBill() {
  const cons = parseFloat($("bill-consultation-fee")?.value) || 0;
  const lab = parseFloat($("bill-lab-charges")?.value) || 0;
  const pharmacy = parseFloat($("bill-pharmacy-charges")?.value) || 0;
  const misc = parseFloat($("bill-misc-charges")?.value) || 0;

  const sub = cons + lab + pharmacy + misc;
  const gst = sub * GST_RATE;
  const tot = sub + gst;

  $("bs-consultation").textContent = fmt(cons);
  $("bs-lab").textContent = fmt(lab);
  $("bs-pharmacy").textContent = fmt(pharmacy);
  $("bs-misc").textContent = fmt(misc);
  $("bs-subtotal").textContent = fmt(sub);
  $("bs-gst").textContent = fmt(gst);
  $("bs-total").textContent = fmt(tot);
}

async function loadCompletedAppts() {
  try {
    const list = await apiGet("/api/receptionist/billing");
    const sel = $("bill-appointment");
    if (!sel) return;
    sel.innerHTML = '<option value="">— Choose completed appointment —</option>';
    list.forEach((a) => {
      const opt = document.createElement("option");
      opt.value = a.appointment_id;
      opt.dataset.fee = a.consultation_fee || 500;
      opt.dataset.pname = a.patient_name || "—";
      opt.dataset.dname = a.doctor_name || "—";
      opt.textContent = `#${a.token_number} — ${opt.dataset.pname} (${opt.dataset.dname}) — ${a.appointment_date}`;
      sel.appendChild(opt);
    });
  } catch (_) {}
}

async function loadTodayCollection() {
  try {
    const data = await apiGet("/api/receptionist/billing/today-summary");
    $("today-collection").textContent = fmt(data.total || 0);
  } catch (_) {
    if ($("today-collection")) $("today-collection").textContent = "₹0.00";
  }
}

document.addEventListener("DOMContentLoaded", async () => {
  const user = checkAuth("receptionist");
  const name = user?.full_name || localStorage.getItem("hms_user_name") || "Receptionist";
  if ($("sidebar-username")) $("sidebar-username").textContent = name;
  if ($("user-avatar-initials")) {
    $("user-avatar-initials").textContent = name.split(" ").map((w) => w[0]).join("").toUpperCase().slice(0, 2);
  }

  const updateClock = () => {
    if ($("topbar-clock")) $("topbar-clock").textContent = new Date().toLocaleTimeString("en-IN");
  };
  updateClock();
  setInterval(updateClock, 1000);

  $$(".nav-item[data-section]").forEach((btn) => {
    btn.addEventListener("click", () => showSection(btn.dataset.section));
  });

  $("btn-logout")?.addEventListener("click", () => {
    if (confirm("Are you sure you want to log out?")) logout();
  });

  $("btn-refresh-queue")?.addEventListener("click", loadQueue);
  $("filter-doctor")?.addEventListener("change", loadQueue);
  $("filter-status")?.addEventListener("change", loadQueue);

  // Load Doctors
  try {
    doctorsList = await apiGet("/api/receptionist/doctors");
    const filterSel = $("filter-doctor");
    const apptSel = $("appt-doctor");
    doctorsList.forEach((d) => {
      const label = `${d.full_name} (${d.department || d.specialization || "—"})`;
      if (filterSel) filterSel.appendChild(new Option(label, d.id));
      if (apptSel) {
        const o = new Option(label, d.id);
        o.dataset.dept = d.department || d.specialization || "";
        apptSel.appendChild(o);
      }
    });
  } catch (_) {}

  // Register Patient
  $("form-register-patient")?.addEventListener("submit", async function (e) {
    e.preventDefault();
    const payload = {
      full_name: $("reg-full_name").value.trim(),
      age: parseInt($("reg-age").value, 10),
      gender: $("reg-gender").value,
      blood_group: $("reg-blood_group").value || null,
      phone: $("reg-phone").value.trim(),
      allergies: $("reg-allergies").value.trim() || null,
      medical_history: $("reg-medical_history").value.trim() || null,
    };

    if (!payload.full_name || !payload.age || !payload.gender || !payload.phone) {
      showAlert("Please fill in all required patient fields.", "warning");
      return;
    }

    try {
      const res = await apiPost("/api/receptionist/register-patient", payload);
      showAlert(`${payload.full_name} registered! Patient ID: ${res.patient_id}`, "success");
      this.reset();
    } catch (_) {}
  });

  // Search Patient
  $("appt-date").min = todayISO();
  $("appt-date").value = todayISO();

  $("btn-search-patient")?.addEventListener("click", async () => {
    const q = $("appt-patient-search").value.trim();
    if (!q) {
      showAlert("Enter phone or name to search.", "warning");
      return;
    }
    try {
      const data = await apiGet(`/api/receptionist/patients?q=${encodeURIComponent(q)}`);
      const p = Array.isArray(data) ? data[0] : null;
      if (!p) {
        $("patient-result-card").style.display = "none";
        showAlert("No matching patient found.", "warning");
        return;
      }
      $("appt-patient-id").value = p.id;
      $("prc-name").textContent = p.full_name;
      $("prc-meta").textContent = `ID: ${p.id} · Age: ${p.age ?? "—"} · ${p.gender ?? "—"} · ${p.blood_group || "—"} · Ph: ${p.phone || "—"}`;
      $("patient-result-card").style.display = "block";
    } catch (_) {}
  });

  $("appt-doctor")?.addEventListener("change", function () {
    const doc = doctorsList.find((d) => String(d.id) === this.value);
    $("appt-doctor-dept").textContent = doc ? `Department: ${doc.department || doc.specialization || "—"}` : "";
  });

  // Book Appointment
  $("form-book-appointment")?.addEventListener("submit", async function (e) {
    e.preventDefault();
    const patient_id = Number($("appt-patient-id").value);
    const doctor_id = Number($("appt-doctor").value);
    const appointment_date = $("appt-date").value;
    const time_slot = $("appt-time_slot").value;
    const symptoms = $("appt-symptoms").value.trim();

    if (!patient_id || !doctor_id || !appointment_date || !time_slot) {
      showAlert("Please select patient, doctor, date, and time slot.", "warning");
      return;
    }

    try {
      const res = await apiPost("/api/receptionist/appointment", {
        patient_id,
        doctor_id,
        appointment_date,
        time_slot,
        symptoms: symptoms || "Walk-in OP Consultation",
      });
      const tokenNum = res.token_number;
      $("token-result-num").textContent = tokenNum;
      $("token-result-info").textContent = `${res.patient_name} → ${res.doctor_name}`;
      $("token-result-slot").textContent = `${appointment_date} · ${time_slot}`;
      $("token-result-box").style.display = "block";
      $("token-placeholder-card").style.display = "none";

      $("print-token-num").textContent = tokenNum;
      $("print-token-info").textContent = `${res.patient_name} → ${res.doctor_name}`;
      $("print-token-slot").textContent = `${appointment_date} · ${time_slot}`;

      showAlert(`Appointment booked! Token #${tokenNum} issued.`, "success");
      loadQueue();
    } catch (_) {}
  });

  $("btn-clear-appt")?.addEventListener("click", () => {
    $("patient-result-card").style.display = "none";
    $("appt-patient-id").value = "";
    $("token-result-box").style.display = "none";
    $("token-placeholder-card").style.display = "block";
  });

  $("btn-print-token")?.addEventListener("click", () => {
    const tpl = $("print-token-tpl").innerHTML;
    const win = window.open("", "_blank", "width=400,height=500");
    win.document.write(`<html><head><title>Token</title></head><body>${tpl}</body></html>`);
    win.document.close();
    win.print();
    win.close();
  });

  // Billing
  ["bill-consultation-fee", "bill-lab-charges", "bill-pharmacy-charges", "bill-misc-charges"].forEach((id) =>
    $(id)?.addEventListener("input", recalcBill)
  );

  $("bill-appointment")?.addEventListener("change", function () {
    const opt = this.options[this.selectedIndex];
    if (!opt?.value) {
      $("bill-appt-info").style.setProperty("display", "none", "important");
      $("bill-consultation-fee").value = 0;
      recalcBill();
      return;
    }
    $("bill-patient-name").value = opt.dataset.pname || "—";
    $("bill-doctor-name").value = opt.dataset.dname || "—";
    $("bill-consultation-fee").value = opt.dataset.fee || 500;
    $("bill-appt-info").style.removeProperty("display");
    $("bill-appt-info").style.display = "flex";
    recalcBill();
  });

  $("form-billing")?.addEventListener("submit", async function (e) {
    e.preventDefault();
    const appointment_id = Number($("bill-appointment").value);
    if (!appointment_id) {
      showAlert("Select a completed appointment to bill.", "warning");
      return;
    }

    const consultation_fee = parseFloat($("bill-consultation-fee").value) || 0;
    const lab_charges = parseFloat($("bill-lab-charges").value) || 0;
    const pharmacy = parseFloat($("bill-pharmacy-charges").value) || 0;
    const misc = parseFloat($("bill-misc-charges").value) || 0;
    const payment_mode = document.querySelector('input[name="pay-mode"]:checked')?.value || "Cash";

    try {
      const res = await apiPost("/api/receptionist/bill", {
        appointment_id,
        consultation_fee,
        lab_charges,
        room_or_misc_charges: pharmacy + misc,
        payment_mode,
      });
      lastBillId = res.bill_id;
      $("btn-download-pdf").disabled = false;
      showAlert(`Bill #${lastBillId} generated (₹${res.total_amount.toFixed(2)}) & Paid!`, "success");
      loadCompletedAppts();
      loadTodayCollection();
    } catch (_) {}
  });

  $("btn-download-pdf")?.addEventListener("click", async () => {
    if (!lastBillId) return;
    try {
      const res = await fetch(`${API_BASE}/api/receptionist/bill/${lastBillId}/pdf`, {
        headers: { Authorization: `Bearer ${getToken()}` },
      });
      if (!res.ok) throw new Error("PDF download failed");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `Bill_${lastBillId}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
    } catch (err) {
      showAlert(err.message, "danger");
    }
  });

  startQueueRefresh();
  loadCompletedAppts();
  loadTodayCollection();
});
