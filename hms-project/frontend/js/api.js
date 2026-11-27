/**
 * MediFlow AI — Hospital Management System
 * api.js | Shared API utility layer + Landing Page Controller
 */

"use strict";

const API_BASE = window.location.protocol.startsWith("http")
  ? window.location.origin
  : "http://localhost:8000";

/* =========================================================
   AUTH STORAGE HELPERS
   ========================================================= */

function getToken() {
  return localStorage.getItem("hms_token");
}

function getUser() {
  try {
    return JSON.parse(localStorage.getItem("hms_user") || "null");
  } catch {
    return null;
  }
}

function setAuth(token, user) {
  localStorage.setItem("hms_token", token);
  localStorage.setItem("hms_user", JSON.stringify(user));
  if (user?.role) localStorage.setItem("hms_role", user.role);
  if (user?.full_name) localStorage.setItem("hms_user_name", user.full_name);
  if (user?.id !== undefined) localStorage.setItem("hms_user_id", String(user.id));
}

function clearAuth() {
  localStorage.removeItem("hms_token");
  localStorage.removeItem("hms_user");
  localStorage.removeItem("hms_role");
  localStorage.removeItem("hms_user_name");
  localStorage.removeItem("hms_user_id");
}

/* =========================================================
   CORE FETCH WRAPPER
   ========================================================= */

async function apiCall(method, endpoint, body = null, isFormData = false) {
  const url = `${API_BASE}${endpoint}`;
  const headers = {};
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (!isFormData) headers["Content-Type"] = "application/json";

  const options = { method, headers };
  if (body !== null) options.body = isFormData ? body : JSON.stringify(body);

  let response;
  try {
    response = await fetch(url, options);
  } catch (networkErr) {
    showAlert("Network error — please check your connection.", "danger");
    throw networkErr;
  }

  if (response.status === 401) {
    clearAuth();
    showAlert("Session expired. Redirecting to login…", "warning");
    setTimeout(() => {
      window.location.href = _resolveRoot("index.html");
    }, 1200);
    const err = new Error("Unauthorized");
    err.status = 401;
    throw err;
  }

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const message =
      (typeof data === "object" && (data.detail || data.message || data.error)) ||
      `HTTP ${response.status}`;
    showAlert(message, "danger");
    const err = new Error(message);
    err.status = response.status;
    err.data = data;
    throw err;
  }

  return data;
}

function apiGet(endpoint) { return apiCall("GET", endpoint); }
function apiPost(endpoint, body) { return apiCall("POST", endpoint, body); }
function apiPut(endpoint, body) { return apiCall("PUT", endpoint, body); }
function apiPatch(endpoint, body) { return apiCall("PATCH", endpoint, body); }
function apiDelete(endpoint) { return apiCall("DELETE", endpoint); }
function apiPostForm(endpoint, formData) { return apiCall("POST", endpoint, formData, true); }

/* =========================================================
   UI FEEDBACK
   ========================================================= */

function showAlert(message, type = "success", duration = 4000) {
  let container = document.getElementById("hms-alert-container");
  if (!container) {
    container = document.createElement("div");
    container.id = "hms-alert-container";
    Object.assign(container.style, {
      position: "fixed",
      top: "1rem",
      right: "1rem",
      zIndex: "9999",
      minWidth: "280px",
      maxWidth: "420px",
    });
    document.body.prepend(container);
  }

  const icons = { success: "✔", danger: "✖", warning: "⚠", info: "ℹ" };
  const alertEl = document.createElement("div");
  alertEl.className = `alert alert-${type} alert-dismissible fade show shadow-sm`;
  alertEl.setAttribute("role", "alert");
  alertEl.innerHTML = `
    <span class="me-2">${icons[type] || "ℹ"}</span>
    <span>${_escapeHtml(String(message))}</span>
    <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
  `;
  container.appendChild(alertEl);

  if (duration > 0) {
    setTimeout(() => {
      alertEl.classList.remove("show");
      alertEl.addEventListener("transitionend", () => alertEl.remove(), { once: true });
    }, duration);
  }
}

/* =========================================================
   FORMATTING HELPERS
   ========================================================= */

function formatDate(dateStr) {
  if (!dateStr) return "—";
  try {
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return dateStr;
    return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
  } catch {
    return dateStr;
  }
}

function formatDateTime(dateStr) {
  if (!dateStr) return "—";
  try {
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return dateStr;
    return d.toLocaleString("en-IN", {
      day: "2-digit", month: "short", year: "numeric",
      hour: "2-digit", minute: "2-digit", hour12: true,
    });
  } catch {
    return dateStr;
  }
}

function formatCurrency(amount) {
  const num = parseFloat(amount);
  if (isNaN(num)) return "₹0.00";
  return "₹" + num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

/* =========================================================
   ROLE GUARD & LOGOUT
   ========================================================= */

function checkAuth(requiredRole = null) {
  const token = getToken();
  const user = getUser();

  if (!token || !user) {
    clearAuth();
    window.location.replace(_resolveRoot("index.html"));
    throw new Error("Not authenticated");
  }

  if (requiredRole !== null && requiredRole !== undefined) {
    const allowed = Array.isArray(requiredRole) ? requiredRole : [requiredRole];
    const userRole = (user.role || "").toLowerCase();
    if (!allowed.map((r) => r.toLowerCase()).includes(userRole)) {
      showAlert(`Access denied. Required role: ${allowed.join(" or ")}.`, "danger");
      setTimeout(() => {
        window.location.replace(_resolveRoot("index.html"));
      }, 1500);
      throw new Error(`Role mismatch: expected ${allowed}, got ${userRole}`);
    }
  }

  return user;
}

function logout() {
  clearAuth();
  window.location.href = _resolveRoot("index.html");
}

function _resolveRoot(page) {
  const path = window.location.pathname;
  const frontendIdx = path.toLowerCase().lastIndexOf("/frontend/");
  if (frontendIdx !== -1) {
    return path.substring(0, frontendIdx + "/frontend/".length) + page;
  }
  return "/" + page;
}

function _escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/* =========================================================
   LANDING PAGE (index.html) AUTO-WIRING
   ========================================================= */

async function _loadPublicQueueBoard() {
  const board = document.getElementById("publicQueueBoard");
  if (!board) return;

  try {
    const res = await fetch(`${API_BASE}/api/public/queue`);
    if (!res.ok) return;
    const list = await res.json();
    if (!Array.isArray(list) || list.length === 0) return;

    const groups = new Map();
    list.forEach((item) => {
      const key = item.doctor_name || "Attending Doctor";
      if (!groups.has(key)) {
        groups.set(key, {
          doctor_name: key,
          department: item.department || "General Medicine",
          serving: null,
          waiting: [],
        });
      }
      const g = groups.get(key);
      const st = (item.status || "").toLowerCase();
      if (st === "in-consultation") g.serving = item;
      else if (st === "waiting") g.waiting.push(item);
    });

    const fmtTok = (n) => `T-${String(n).padStart(3, "0")}`;
    board.innerHTML = Array.from(groups.values())
      .map((g, idx) => {
        const servingToken = g.serving ? fmtTok(g.serving.token_number) : "—";
        const colorStyle = idx % 2 === 1 ? 'style="color:#facc15;"' : "";
        const nextRows = g.waiting.slice(0, 2).map(
          (w, i) => `
          <div class="d-flex justify-content-between py-1 ${i === 0 && g.waiting.length > 1 ? "border-bottom border-secondary border-opacity-25" : ""}">
            <span>Next: <strong class="text-white">${fmtTok(w.token_number)}</strong></span>
            <span>~${(i + 1) * 15} mins</span>
          </div>`
        ).join("");

        return `
          <div class="col-md-6">
            <div class="tv-doctor-col">
              <div class="d-flex justify-content-between align-items-center mb-2">
                <span class="fw-semibold text-white">${_escapeHtml(g.doctor_name)}</span>
                <span class="badge bg-info bg-opacity-25 text-info">${_escapeHtml(g.department)}</span>
              </div>
              <div class="p-3 rounded-3 bg-dark text-center my-2">
                <div class="text-uppercase small text-secondary fw-semibold">
                  ${g.serving ? "Now Serving" : "Room Ready"}
                </div>
                <div class="token-badge-lg" ${colorStyle}>${servingToken}</div>
                <div class="small text-light">${g.serving ? _escapeHtml(g.serving.time_slot || "In Consultation") : "Next patient ready"}</div>
              </div>
              <div class="small text-secondary mt-2">
                ${nextRows || '<div class="text-center py-1">No waiting tokens</div>'}
              </div>
            </div>
          </div>`;
      })
      .join("");
  } catch (_) {}
}

document.addEventListener("DOMContentLoaded", () => {
  // Public TV board on index.html
  if (document.getElementById("publicQueueBoard")) {
    _loadPublicQueueBoard();
    setInterval(_loadPublicQueueBoard, 10000);
  }

  // Login Form on index.html
  const loginForm = document.getElementById("loginForm");
  if (loginForm) {
    loginForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = document.getElementById("loginError");
      if (errBox) errBox.classList.add("d-none");

      const email = document.getElementById("loginEmail")?.value.trim();
      const password = document.getElementById("loginPassword")?.value;
      if (!email || !password) return;

      try {
        const res = await fetch(`${API_BASE}/api/auth/login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email, password }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Invalid credentials");

        const userObj = data.user || { id: "", role: "patient", full_name: "User", email };
        setAuth(data.access_token, userObj);

        const routes = {
          admin: "admin.html",
          doctor: "doctor.html",
          receptionist: "receptionist.html",
          patient: "patient.html",
        };
        window.location.href = routes[userObj.role] || "patient.html";
      } catch (err) {
        if (errBox) {
          errBox.textContent = err.message;
          errBox.classList.remove("d-none");
        } else {
          showAlert(err.message, "danger");
        }
      }
    });
  }

  // Register Form on index.html
  const registerForm = document.getElementById("registerForm");
  if (registerForm) {
    registerForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const full_name = document.getElementById("regName")?.value.trim();
      const email = document.getElementById("regEmail")?.value.trim();
      const phone = document.getElementById("regPhone")?.value.trim();
      const ageVal = document.getElementById("regAge")?.value;
      const gender = document.getElementById("regGender")?.value;
      const blood_group = document.getElementById("regBlood")?.value;
      const password = document.getElementById("regPassword")?.value;

      try {
        await apiPost("/api/auth/register", {
          full_name,
          email,
          password,
          phone,
          role: "patient",
        });

        // Auto-login & save patient demographics if provided
        const loginRes = await apiPost("/api/auth/login", { email, password });
        setAuth(loginRes.access_token, loginRes.user);
        if (ageVal || gender || blood_group) {
          await apiPut("/api/patient/profile", {
            age: ageVal ? parseInt(ageVal, 10) : undefined,
            gender: gender || undefined,
            blood_group: blood_group || undefined,
            phone: phone || undefined,
          }).catch(() => {});
        }
        window.location.href = "patient.html";
      } catch (_) {}
    });
  }
});
