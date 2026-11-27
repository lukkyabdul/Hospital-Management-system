/**
 * MediFlow AI — Admin Console JavaScript
 * Drives admin.html using /api/admin/* endpoints and api.js helpers.
 */

"use strict";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
let deptData = [];
let staffData = [];
let staffFilter = "all";
let auditData = [];
let auditPage = 1;
const AUDIT_PAGE_SIZE = 25;
let _deleteContext = null;

function escHtml(str) {
  return String(str ?? "—")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function loadingRow(cols) {
  return `<tr><td colspan="${cols}" class="empty-state"><i class="fa-solid fa-spinner fa-spin me-2"></i>Loading…</td></tr>`;
}

function emptyRow(cols, msg = "No records found.") {
  return `<tr><td colspan="${cols}" class="empty-state"><i class="fa-solid fa-inbox d-block mb-1"></i>${escHtml(msg)}</td></tr>`;
}

function initials(name = "") {
  return name.split(" ").map((w) => w[0] || "").slice(0, 2).join("").toUpperCase() || "A";
}

function activateSection(key) {
  const map = {
    dashboard: "sec-dashboard",
    departments: "sec-departments",
    staff: "sec-staff",
    audit: "sec-audit",
  };
  const titles = {
    dashboard: "Dashboard",
    departments: "Departments",
    staff: "Staff Management",
    audit: "Audit Logs",
  };

  Object.entries(map).forEach(([k, id]) => {
    document.getElementById(id)?.classList.toggle("active", k === key);
  });
  document.querySelectorAll(".nav-link-item").forEach((el) => {
    el.classList.toggle("active", el.dataset.section === key);
  });
  const titleEl = document.getElementById("topbarTitle");
  if (titleEl) titleEl.textContent = titles[key] || "Dashboard";

  if (key === "dashboard") loadDashboard();
  if (key === "departments") loadDepartments();
  if (key === "staff") {
    loadDepartmentsDropdown();
    loadStaff();
  }
  if (key === "audit") loadAuditLogs();
}

async function loadDashboard() {
  try {
    const stats = await apiGet("/api/admin/dashboard");
    document.getElementById("kpiPatients").textContent = (stats.total_patients ?? 0).toLocaleString("en-IN");
    document.getElementById("kpiDoctors").textContent = (stats.active_doctors ?? 0).toLocaleString("en-IN");
    document.getElementById("kpiTodayOP").textContent = (stats.todays_op_count ?? 0).toLocaleString("en-IN");
    document.getElementById("kpiRevenue").textContent = formatCurrency(stats.total_revenue ?? 0);

    const logs = await apiGet("/api/admin/audit-logs?limit=8").catch(() => []);
    const actBody = document.getElementById("recentActivityBody");
    if (actBody) {
      actBody.innerHTML = logs.length
        ? logs
            .map(
              (l) => `
          <tr>
            <td>${escHtml(l.user_name || "System")}</td>
            <td>${escHtml(l.action)}</td>
            <td class="text-nowrap">${formatDateTime(l.timestamp)}</td>
          </tr>`
            )
            .join("")
        : emptyRow(3, "No recent activity");
    }

    const depts = await apiGet("/api/admin/departments").catch(() => []);
    const dovBody = document.getElementById("deptOverviewBody");
    if (dovBody) {
      dovBody.innerHTML = depts.length
        ? depts
            .map(
              (d) => `
          <tr>
            <td class="fw-semibold">${escHtml(d.name)}</td>
            <td><span class="badge bg-primary bg-opacity-10 text-primary">${d.doctor_count ?? 0}</span></td>
            <td><span class="status-badge badge-active">₹${Number(d.base_consultation_fee || 0).toFixed(0)}</span></td>
          </tr>`
            )
            .join("")
        : emptyRow(3, "No departments found");
    }
  } catch (err) {
    showAlert("Failed to load dashboard: " + err.message, "danger");
  }
}

async function loadDepartments() {
  const tbody = document.getElementById("deptTableBody");
  if (tbody) tbody.innerHTML = loadingRow(6);
  try {
    deptData = await apiGet("/api/admin/departments");
    renderDeptTable(deptData);
  } catch (err) {
    if (tbody) tbody.innerHTML = emptyRow(6, "Failed to load departments");
  }
}

function renderDeptTable(data) {
  const tbody = document.getElementById("deptTableBody");
  if (!tbody) return;
  if (!data.length) {
    tbody.innerHTML = emptyRow(6, "No departments found");
    return;
  }
  tbody.innerHTML = data
    .map(
      (d, i) => `
      <tr>
        <td>${i + 1}</td>
        <td><strong>${escHtml(d.name)}</strong></td>
        <td class="text-muted" style="max-width:260px;white-space:normal">${escHtml(d.description || "—")}</td>
        <td><span class="badge bg-primary bg-opacity-10 text-primary">${d.doctor_count ?? 0}</span></td>
        <td class="fw-semibold text-success">₹${Number(d.base_consultation_fee || 0).toFixed(2)}</td>
        <td>
          <button class="table-action-btn edit" onclick="openEditDept(${d.id})" title="Edit">
            <i class="fa-solid fa-pen-to-square"></i>
          </button>
          <button class="table-action-btn del" onclick="confirmDelete('dept', ${d.id}, '${escHtml(d.name)}')" title="Delete">
            <i class="fa-solid fa-trash"></i>
          </button>
        </td>
      </tr>`
    )
    .join("");
}

window.openEditDept = function (id) {
  const d = deptData.find((x) => x.id === id);
  if (!d) return;
  document.getElementById("deptId").value = d.id;
  document.getElementById("deptName").value = d.name || "";
  document.getElementById("deptDesc").value = d.description || "";
  document.getElementById("deptFee").value = d.base_consultation_fee ?? 500;
  document.getElementById("deptModalTitle").textContent = "Edit Department";
  new bootstrap.Modal(document.getElementById("deptModal")).show();
};

async function loadDepartmentsDropdown() {
  try {
    const depts = await apiGet("/api/admin/departments");
    deptData = depts;
    const opts = depts.map((d) => `<option value="${d.id}">${escHtml(d.name)}</option>`).join("");
    const docDept = document.getElementById("doctorDept");
    const recDept = document.getElementById("receptDept");
    if (docDept) docDept.innerHTML = '<option value="">Select Department</option>' + opts;
    if (recDept) recDept.innerHTML = '<option value="">General / All Departments</option>' + opts;
  } catch (_) {}
}

async function loadStaff() {
  const tbody = document.getElementById("staffTableBody");
  if (tbody) tbody.innerHTML = loadingRow(8);
  try {
    const data = await apiGet("/api/admin/staff");
    const doctors = (data.doctors || []).map((d) => ({ ...d, _role: "doctor" }));
    const recepts = (data.receptionists || []).map((r) => ({ ...r, _role: "receptionist" }));
    staffData = [...doctors, ...recepts];
    renderStaffTable();
  } catch (err) {
    if (tbody) tbody.innerHTML = emptyRow(8, "Failed to load staff");
  }
}

function renderStaffTable() {
  const q = (document.getElementById("staffSearch")?.value || "").toLowerCase();
  const data = staffData.filter((s) => {
    const roleOk = staffFilter === "all" || s._role === staffFilter;
    const qOk =
      !q ||
      (s.full_name || "").toLowerCase().includes(q) ||
      (s.email || "").toLowerCase().includes(q) ||
      (s.specialization || "").toLowerCase().includes(q);
    return roleOk && qOk;
  });

  const tbody = document.getElementById("staffTableBody");
  if (!tbody) return;
  if (!data.length) {
    tbody.innerHTML = emptyRow(8, "No staff members found");
    return;
  }

  tbody.innerHTML = data
    .map((s, i) => {
      const name = escHtml(s.full_name || "—");
      const dept = s.department_name || "All Departments";
      const active = s._role === "doctor" ? s.is_available !== false : true;
      return `
      <tr>
        <td>${i + 1}</td>
        <td>
          <div class="d-flex align-items-center gap-2">
            <div class="avatar-circle" style="font-size:.65rem">${initials(s.full_name || "")}</div>
            ${name}
          </div>
        </td>
        <td><span class="status-badge ${s._role === "doctor" ? "badge-doctor" : "badge-recept"}">${s._role === "doctor" ? "Doctor" : "Receptionist"}</span></td>
        <td><span class="status-badge badge-dept">${escHtml(dept)}</span></td>
        <td>${escHtml(s.email || "—")}</td>
        <td>${escHtml(s.specialization || "—")}</td>
        <td><span class="status-badge ${active ? "badge-active" : "badge-inactive"}">${active ? "Active" : "Inactive"}</span></td>
        <td>
          <button class="table-action-btn del" onclick="confirmDelete('${s._role}', ${s.id}, '${name}')" title="Delete">
            <i class="fa-solid fa-trash"></i>
          </button>
        </td>
      </tr>`;
    })
    .join("");
}

function buildDaysCheckboxes() {
  const container = document.getElementById("availDaysCheckboxes");
  if (!container) return;
  container.className = "d-flex flex-wrap gap-2";
  container.innerHTML = DAYS.map(
    (day) => `
    <div class="form-check">
      <input class="form-check-input" type="checkbox" value="${day}" id="day_${day}" checked />
      <label class="form-check-label" for="day_${day}" style="font-size:.82rem">${day}</label>
    </div>`
  ).join("");
}

function getAvailDaysString() {
  return [...document.querySelectorAll("#availDaysCheckboxes input:checked")]
    .map((c) => c.value)
    .join(",");
}

async function loadAuditLogs() {
  const tbody = document.getElementById("auditTableBody");
  if (tbody) tbody.innerHTML = loadingRow(8);
  try {
    auditData = await apiGet("/api/admin/audit-logs?limit=200");
    auditPage = 1;
    renderAuditTable();
  } catch (err) {
    if (tbody) tbody.innerHTML = emptyRow(8, "Failed to load audit logs");
  }
}

function renderAuditTable() {
  const q = (document.getElementById("auditSearch")?.value || "").toLowerCase();
  const actionFilter = (document.getElementById("auditActionFilter")?.value || "").toLowerCase();
  const filtered = auditData.filter((l) => {
    const aOk = !actionFilter || (l.action || "").toLowerCase().includes(actionFilter);
    const qOk =
      !q ||
      (l.user_name || "").toLowerCase().includes(q) ||
      (l.action || "").toLowerCase().includes(q);
    return aOk && qOk;
  });

  const total = filtered.length;
  const pages = Math.ceil(total / AUDIT_PAGE_SIZE) || 1;
  if (auditPage > pages) auditPage = pages;
  const slice = filtered.slice((auditPage - 1) * AUDIT_PAGE_SIZE, auditPage * AUDIT_PAGE_SIZE);

  document.getElementById("auditCountLabel").textContent = `Showing ${slice.length} of ${total} entries`;
  document.getElementById("auditPageLabel").textContent = `Page ${auditPage} / ${pages}`;
  document.getElementById("auditPrevBtn").disabled = auditPage <= 1;
  document.getElementById("auditNextBtn").disabled = auditPage >= pages;

  const tbody = document.getElementById("auditTableBody");
  if (!tbody) return;
  if (!slice.length) {
    tbody.innerHTML = emptyRow(8, "No audit log entries found");
    return;
  }

  tbody.innerHTML = slice
    .map(
      (l, i) => `
      <tr>
        <td>${(auditPage - 1) * AUDIT_PAGE_SIZE + i + 1}</td>
        <td>${escHtml(l.user_name || "System")}</td>
        <td><span class="status-badge badge-dept" style="font-size:.7rem">${escHtml(l.user_role || "system")}</span></td>
        <td><span class="audit-UPDATE">LOG</span></td>
        <td>System</td>
        <td>${escHtml(l.action)}</td>
        <td>—</td>
        <td style="white-space:nowrap">${formatDateTime(l.timestamp)}</td>
      </tr>`
    )
    .join("");
}

window.confirmDelete = function (type, id, name) {
  _deleteContext = { type, id };
  document.getElementById("deleteConfirmMsg").textContent = `Delete ${type} "${name}"? This action cannot be undone.`;
  new bootstrap.Modal(document.getElementById("confirmDeleteModal")).show();
};

document.addEventListener("DOMContentLoaded", () => {
  const user = checkAuth("admin");
  const name = user?.full_name || localStorage.getItem("hms_user_name") || "Admin";
  const sideName = document.getElementById("sidebarAdminName");
  const topAvatar = document.getElementById("topbarAvatar");
  if (sideName) sideName.textContent = name;
  if (topAvatar) topAvatar.textContent = initials(name);

  const updateClock = () => {
    const el = document.getElementById("liveClock");
    if (el) el.textContent = new Date().toLocaleTimeString("en-IN");
  };
  updateClock();
  setInterval(updateClock, 1000);

  buildDaysCheckboxes();
  loadDashboard();

  document.querySelectorAll(".nav-link-item").forEach((el) => {
    el.addEventListener("click", () => activateSection(el.dataset.section));
  });
  document.getElementById("viewAllAuditBtn")?.addEventListener("click", () => activateSection("audit"));
  document.getElementById("sidebarToggle")?.addEventListener("click", () => {
    document.getElementById("sidebar")?.classList.toggle("open");
  });
  document.getElementById("logoutBtn")?.addEventListener("click", () => {
    if (confirm("Are you sure you want to logout?")) logout();
  });

  document.getElementById("deptSearch")?.addEventListener("input", function () {
    const q = this.value.toLowerCase();
    renderDeptTable(
      deptData.filter(
        (d) => d.name.toLowerCase().includes(q) || (d.description || "").toLowerCase().includes(q)
      )
    );
  });

  document.getElementById("addDeptBtn")?.addEventListener("click", () => {
    document.getElementById("deptId").value = "";
    document.getElementById("deptModalTitle").textContent = "Add Department";
    document.getElementById("deptForm")?.reset();
    document.getElementById("deptFee").value = "500";
    new bootstrap.Modal(document.getElementById("deptModal")).show();
  });

  document.getElementById("saveDeptBtn")?.addEventListener("click", async () => {
    const id = document.getElementById("deptId").value;
    const name = document.getElementById("deptName").value.trim();
    const description = document.getElementById("deptDesc").value.trim();
    const base_consultation_fee = parseFloat(document.getElementById("deptFee").value) || 500;
    if (!name) {
      showAlert("Department name is required.", "warning");
      return;
    }
    const payload = { name, description, base_consultation_fee };
    try {
      if (id) {
        await apiPut(`/api/admin/departments/${id}`, payload);
        showAlert("Department updated successfully", "success");
      } else {
        await apiPost("/api/admin/departments", payload);
        showAlert("Department added successfully", "success");
      }
      bootstrap.Modal.getInstance(document.getElementById("deptModal"))?.hide();
      loadDepartments();
    } catch (_) {}
  });

  document.getElementById("staffSearch")?.addEventListener("input", renderStaffTable);
  document.querySelectorAll(".staff-filter").forEach((btn) => {
    btn.addEventListener("click", function () {
      document.querySelectorAll(".staff-filter").forEach((b) => b.classList.remove("active"));
      this.classList.add("active");
      staffFilter = this.dataset.role;
      renderStaffTable();
    });
  });

  document.getElementById("addDoctorBtn")?.addEventListener("click", async () => {
    await loadDepartmentsDropdown();
    document.getElementById("doctorForm")?.reset();
    new bootstrap.Modal(document.getElementById("addDoctorModal")).show();
  });

  document.getElementById("saveDoctorBtn")?.addEventListener("click", async () => {
    const payload = {
      full_name: document.getElementById("doctorName").value.trim(),
      email: document.getElementById("doctorEmail").value.trim(),
      password: document.getElementById("doctorPassword").value,
      department_id: Number(document.getElementById("doctorDept").value),
      specialization: document.getElementById("doctorSpecialization").value.trim(),
      qualification: document.getElementById("doctorQualification").value.trim(),
      phone: document.getElementById("doctorPhone").value.trim() || null,
      available_days: getAvailDaysString() || "Mon,Tue,Wed,Thu,Fri",
      is_available: document.getElementById("doctorStatus").value === "active",
    };
    if (!payload.full_name || !payload.email || !payload.password || !payload.department_id) {
      showAlert("Please fill all required doctor fields.", "warning");
      return;
    }
    try {
      await apiPost("/api/admin/staff/doctor", payload);
      showAlert("Doctor created successfully", "success");
      bootstrap.Modal.getInstance(document.getElementById("addDoctorModal"))?.hide();
      loadStaff();
    } catch (_) {}
  });

  document.getElementById("addReceptBtn")?.addEventListener("click", () => {
    document.getElementById("receptForm")?.reset();
    new bootstrap.Modal(document.getElementById("addReceptModal")).show();
  });

  document.getElementById("saveReceptBtn")?.addEventListener("click", async () => {
    const payload = {
      full_name: document.getElementById("receptName").value.trim(),
      email: document.getElementById("receptEmail").value.trim(),
      password: document.getElementById("receptPassword").value,
      phone: document.getElementById("receptPhone").value.trim() || null,
    };
    if (!payload.full_name || !payload.email || !payload.password) {
      showAlert("Please fill all required receptionist fields.", "warning");
      return;
    }
    try {
      await apiPost("/api/admin/staff/receptionist", payload);
      showAlert("Receptionist created successfully", "success");
      bootstrap.Modal.getInstance(document.getElementById("addReceptModal"))?.hide();
      loadStaff();
    } catch (_) {}
  });

  document.getElementById("confirmDeleteBtn")?.addEventListener("click", async () => {
    if (!_deleteContext) return;
    const { type, id } = _deleteContext;
    try {
      if (type === "dept") {
        await apiDelete(`/api/admin/departments/${id}`);
        loadDepartments();
      } else {
        await apiDelete(`/api/admin/staff/${type}/${id}`);
        loadStaff();
      }
      showAlert("Deleted successfully", "success");
      bootstrap.Modal.getInstance(document.getElementById("confirmDeleteModal"))?.hide();
    } catch (_) {}
    _deleteContext = null;
  });

  document.getElementById("auditSearch")?.addEventListener("input", () => {
    auditPage = 1;
    renderAuditTable();
  });
  document.getElementById("auditActionFilter")?.addEventListener("change", () => {
    auditPage = 1;
    renderAuditTable();
  });
  document.getElementById("auditRefreshBtn")?.addEventListener("click", loadAuditLogs);
  document.getElementById("auditPrevBtn")?.addEventListener("click", () => {
    auditPage--;
    renderAuditTable();
  });
  document.getElementById("auditNextBtn")?.addEventListener("click", () => {
    auditPage++;
    renderAuditTable();
  });
});
