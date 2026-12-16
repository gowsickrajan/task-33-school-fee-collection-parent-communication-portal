/* Smart School Fee Collection & Parent Communication Portal - Frontend Application */

const state = {
  user: null,
  activeTab: "dashboard",
  studentsPage: 1,
  duesPage: 1,
  historyPage: 1,
  unpaidPage: 1,
  privacyPage: 1,
  feeSubTab: "dues",
  parentLookupCache: null,
};

function esc(val) {
  return String(val ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[ch]);
}

function formatINR(num) {
  const n = Number(num || 0);
  return "₹" + n.toLocaleString("en-IN", { maximumFractionDigits: 0 });
}

function formatINRExact(num) {
  const n = Number(num || 0);
  return "₹" + n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function statusBadge(status) {
  const s = String(status || "").toUpperCase();
  const clsMap = {
    PAID: "badge-paid",
    SUCCESS: "badge-success",
    DELIVERED: "badge-delivered",
    READ: "badge-read",
    PARTIAL: "badge-partial",
    PENDING: "badge-pending",
    OVERDUE: "badge-overdue",
    FAILED: "badge-failed",
    CANCELLED: "badge-neutral",
    SMS_BASIC: "badge-sms",
    APP_WEB: "badge-info",
  };
  return `<span class="badge ${clsMap[s] || "badge-neutral"}">${esc(s)}</span>`;
}

function toast(msg, type = "info") {
  const container = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => el.remove(), 3800);
}

async function api(url, options = {}) {
  const opts = {
    credentials: "include",
    headers: { ...(options.headers || {}) },
    ...options,
  };
  if (opts.body && !(opts.body instanceof FormData)) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = typeof opts.body === "string" ? opts.body : JSON.stringify(opts.body);
  }
  const res = await fetch(url, opts);
  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await res.json() : await res.text();
  if (!res.ok) {
    if (res.status === 401 && state.user) {
      state.user = null;
      showLoginView();
    }
    const detail = typeof data === "object" && data.detail ? data.detail : `Request failed (${res.status})`;
    throw new Error(detail);
  }
  return data;
}

function openModal(html) {
  const backdrop = document.getElementById("modal-backdrop");
  const box = document.getElementById("modal-box");
  box.innerHTML = html;
  backdrop.classList.remove("hidden");
}

function closeModal() {
  document.getElementById("modal-backdrop").classList.add("hidden");
  document.getElementById("modal-box").innerHTML = "";
}

document.getElementById("modal-backdrop").addEventListener("click", (e) => {
  if (e.target.id === "modal-backdrop") closeModal();
});

function toggleSidebar() {
  document.getElementById("sidebar").classList.toggle("open");
}

/* ==================== AUTH & NAVIGATION ==================== */

function fillDemoCreds(username, password) {
  document.getElementById("login-username").value = username;
  document.getElementById("login-password").value = password;
}

function showLoginView() {
  document.getElementById("login-view").classList.remove("hidden");
  document.getElementById("admin-shell").classList.add("hidden");
  document.getElementById("parent-view").classList.add("hidden");
}

function showAdminShell() {
  document.getElementById("login-view").classList.add("hidden");
  document.getElementById("parent-view").classList.add("hidden");
  document.getElementById("admin-shell").classList.remove("hidden");
  document.getElementById("sidebar-user-name").textContent = state.user.full_name;
  document.getElementById("sidebar-user-role").textContent = state.user.role.replace("_", " ").toUpperCase();
  switchTab(state.activeTab || "dashboard");
}

function openParentPortal() {
  document.getElementById("login-view").classList.add("hidden");
  document.getElementById("admin-shell").classList.add("hidden");
  document.getElementById("parent-view").classList.remove("hidden");
}

function backToLogin() {
  if (state.user) {
    showAdminShell();
  } else {
    showLoginView();
  }
}

document.getElementById("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const errBox = document.getElementById("login-error");
  errBox.classList.add("hidden");
  try {
    const data = await api("/api/auth/login", {
      method: "POST",
      body: {
        username: document.getElementById("login-username").value.trim(),
        password: document.getElementById("login-password").value,
      },
    });
    state.user = data.user;
    state.activeTab = "dashboard";
    toast(`Welcome, ${data.user.full_name}`, "success");
    showAdminShell();
  } catch (err) {
    errBox.textContent = err.message;
    errBox.classList.remove("hidden");
  }
});

async function logout() {
  try {
    await api("/api/auth/logout", { method: "POST" });
  } catch (_) {}
  state.user = null;
  toast("Signed out securely.", "info");
  showLoginView();
}

const TAB_TITLES = {
  dashboard: "School Fee & Communication Dashboard",
  students: "Student Directory & Guardian Records",
  fees: "Fee Management, UPI Demo & Receipts",
  unpaid: "Unpaid & Overdue Fee Office Report",
  notifications: "Parent Communication & SMS Delivery",
  analytics: "School Collection & Delivery Analytics",
  privacy: "DPDP Act Consent & Security Audit",
};

function switchTab(tab) {
  state.activeTab = tab;
  document.querySelectorAll(".nav-item").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tab);
  });
  document.getElementById("page-title").textContent = TAB_TITLES[tab] || "Dashboard";
  document.getElementById("sidebar").classList.remove("open");

  if (tab === "dashboard") loadDashboard();
  else if (tab === "students") loadStudentsTab();
  else if (tab === "fees") loadFeesTab();
  else if (tab === "unpaid") loadUnpaidTab();
  else if (tab === "notifications") loadNotificationsTab();
  else if (tab === "analytics") loadAnalyticsTab();
  else if (tab === "privacy") loadPrivacyTab();
}

/* ==================== SVG CHART HELPERS ==================== */

function renderClassChartSvg(rows) {
  if (!rows || !rows.length) return "<p>No class data.</p>";
  const w = 640, h = 230, padL = 46, padB = 34, padT = 16, padR = 12;
  const maxVal = Math.max(...rows.map((r) => Number(r.collected) + Number(r.pending)), 1);
  const innerW = w - padL - padR;
  const innerH = h - padT - padB;
  const step = innerW / rows.length;
  const barW = Math.max(14, step * 0.56);

  let bars = "";
  rows.forEach((r, i) => {
    const x = padL + i * step + (step - barW) / 2;
    const colH = (Number(r.collected) / maxVal) * innerH;
    const penH = (Number(r.pending) / maxVal) * innerH;
    const colY = padT + innerH - colH;
    const penY = colY - penH;
    bars += `
      <rect x="${x.toFixed(1)}" y="${colY.toFixed(1)}" width="${barW.toFixed(1)}" height="${colH.toFixed(1)}" rx="3" fill="#059669">
        <title>Class ${esc(r.class_name)} Collected: ${formatINR(r.collected)}</title>
      </rect>
      <rect x="${x.toFixed(1)}" y="${penY.toFixed(1)}" width="${barW.toFixed(1)}" height="${penH.toFixed(1)}" rx="3" fill="#f59e0b">
        <title>Class ${esc(r.class_name)} Pending: ${formatINR(r.pending)}</title>
      </rect>
      <text x="${(x + barW / 2).toFixed(1)}" y="${h - 12}" text-anchor="middle" font-size="11" font-weight="600" fill="#334155">${esc(r.class_name)}</text>
    `;
  });

  const midLabel = formatINR(maxVal / 2);
  const topLabel = formatINR(maxVal);
  return `
    <svg viewBox="0 0 ${w} ${h}" style="width:100%; height:auto; display:block;">
      <line x1="${padL}" y1="${padT}" x2="${w - padR}" y2="${padT}" stroke="#e2e8f0" stroke-dasharray="3 3"/>
      <line x1="${padL}" y1="${padT + innerH / 2}" x2="${w - padR}" y2="${padT + innerH / 2}" stroke="#e2e8f0" stroke-dasharray="3 3"/>
      <line x1="${padL}" y1="${padT + innerH}" x2="${w - padR}" y2="${padT + innerH}" stroke="#cbd5e1"/>
      <text x="${padL - 6}" y="${padT + 4}" text-anchor="end" font-size="10" fill="#64748b">${esc(topLabel)}</text>
      <text x="${padL - 6}" y="${padT + innerH / 2 + 4}" text-anchor="end" font-size="10" fill="#64748b">${esc(midLabel)}</text>
      <text x="${padL - 6}" y="${padT + innerH + 4}" text-anchor="end" font-size="10" fill="#64748b">₹0</text>
      ${bars}
    </svg>
    <div style="display:flex; gap:16px; font-size:12px; color:var(--slate-700); margin-top:6px;">
      <span><span style="display:inline-block;width:10px;height:10px;background:#059669;border-radius:2px;"></span> Collected</span>
      <span><span style="display:inline-block;width:10px;height:10px;background:#f59e0b;border-radius:2px;"></span> Pending / Overdue</span>
    </div>
  `;
}

function renderMethodChartBars(rows) {
  if (!rows || !rows.length) return "<p>No payment data.</p>";
  const total = rows.reduce((s, r) => s + Number(r.total_amount), 0) || 1;
  const palette = ["#2563eb", "#059669", "#d97706", "#7c3aed", "#0f2942"];
  return rows.map((r, idx) => {
    const pct = ((Number(r.total_amount) / total) * 100).toFixed(1);
    const color = palette[idx % palette.length];
    return `
      <div style="margin-bottom:10px;">
        <div style="display:flex; justify-content:space-between; font-size:12.5px; font-weight:600; margin-bottom:4px;">
          <span>${esc(r.payment_method)} (${r.txn_count} txns)</span>
          <span>${formatINR(r.total_amount)} (${pct}%)</span>
        </div>
        <div style="background:var(--slate-100); height:9px; border-radius:999px; overflow:hidden;">
          <div style="width:${pct}%; background:${color}; height:100%;"></div>
        </div>
      </div>
    `;
  }).join("");
}

/* ==================== TAB 1: DASHBOARD ==================== */

async function loadDashboard() {
  const el = document.getElementById("tab-content");
  el.innerHTML = `<div class="card">Loading dashboard telemetry...</div>`;
  try {
    const data = await api("/api/dashboard/summary");
    const k = data.kpis;
    const n = data.notification_status;

    el.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Total Active Students</div>
          <div class="kpi-value">${k.total_students.toLocaleString("en-IN")}</div>
          <div class="kpi-sub">CBSE Classes I – XII</div>
        </div>
        <div class="kpi-card green">
          <div class="kpi-label">Total Fee Collection</div>
          <div class="kpi-value">${formatINR(k.total_fee_collection)}</div>
          <div class="kpi-sub">${esc(data.active_term)}: ${formatINR(k.current_term_collection)}</div>
        </div>
        <div class="kpi-card amber">
          <div class="kpi-label">Total Pending Fees</div>
          <div class="kpi-value">${formatINR(k.total_pending_fees)}</div>
          <div class="kpi-sub">${esc(data.active_term)} Pending: ${formatINR(k.current_term_pending)}</div>
        </div>
        <div class="kpi-card blue">
          <div class="kpi-label">Paid / Unpaid (${esc(data.active_term)})</div>
          <div class="kpi-value">${k.paid_students} / ${k.unpaid_students}</div>
          <div class="kpi-sub">Overdue: ${k.overdue_students} | Partial: ${k.partial_students}</div>
        </div>
        <div class="kpi-card red">
          <div class="kpi-label">Late / Overdue Rate</div>
          <div class="kpi-value">${k.late_payment_percentage}%</div>
          <div class="kpi-sub">Target after rollout: &lt; 8.0%</div>
        </div>
        <div class="kpi-card green">
          <div class="kpi-label">Parent Notice Delivery</div>
          <div class="kpi-value">${n.delivery_rate_pct}%</div>
          <div class="kpi-sub">Same-Day SLA: ${k.same_day_notice_pct}% (${n.sms_basic_phone} SMS)</div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Class-wise Fee Collection (${esc(data.active_term)})</h2>
            <button class="btn btn-outline btn-sm" onclick="switchTab('analytics')">Full Analytics</button>
          </div>
          ${renderClassChartSvg(data.charts.class_wise_collection)}
        </div>
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Payment Method Breakdown</h2>
            <span class="badge badge-info">All Confirmed Txns</span>
          </div>
          ${renderMethodChartBars(data.charts.payment_method_breakdown)}
          <hr style="border:none;border-top:1px solid var(--slate-200);margin:14px 0;"/>
          <div style="display:flex;justify-content:space-between;font-size:12.5px;">
            <span><strong>App/Web Alerts:</strong> ${n.app_web.toLocaleString("en-IN")}</span>
            <span><strong>Basic-Phone SMS:</strong> ${n.sms_basic_phone.toLocaleString("en-IN")}</span>
          </div>
          <div style="font-size:12px; color:var(--slate-500); margin-top:6px;">
            DPDP Parental Consent: ${data.privacy_summary.comm_consented_students} / ${data.privacy_summary.total_students} students consented.
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Recent Fee Transactions</h2>
          <div style="display:flex; gap:8px;">
            <button class="btn btn-outline btn-sm" onclick="switchTab('unpaid')">Unpaid Office Report</button>
            <button class="btn btn-primary btn-sm" onclick="switchTab('fees')">Collect / UPI Demo</button>
          </div>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Payment Ref</th>
                <th>Student</th>
                <th>Class</th>
                <th>Amount</th>
                <th>Method</th>
                <th>Status</th>
                <th>Receipt</th>
              </tr>
            </thead>
            <tbody>
              ${data.recent_transactions.map((t) => `
                <tr>
                  <td><code>${esc(t.payment_reference)}</code></td>
                  <td><strong>${esc(t.student_name)}</strong><br/><small style="color:var(--slate-500)">${esc(t.student_code)}</small></td>
                  <td>${esc(t.class_name)}-${esc(t.section)}</td>
                  <td><strong>${formatINRExact(t.amount)}</strong></td>
                  <td>${esc(t.payment_method)}</td>
                  <td>${statusBadge(t.status)}</td>
                  <td>
                    ${t.receipt_number
                      ? `<button class="btn btn-outline btn-sm" onclick="viewReceiptModal('${esc(t.receipt_number)}')">${esc(t.receipt_number)}</button>`
                      : `<span style="color:var(--slate-500);font-size:12px;">Awaiting Confirm</span>`}
                  </td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;
  } catch (err) {
    el.innerHTML = `<div class="alert-banner alert-error">${esc(err.message)}</div>`;
  }
}

/* ==================== TAB 2: STUDENT MANAGEMENT ==================== */

async function loadStudentsTab() {
  const el = document.getElementById("tab-content");
  const canEdit = ["super_admin", "accounts_officer"].includes(state.user.role);

  el.innerHTML = `
    <div class="card">
      <div class="card-header">
        <h2 class="card-title">Student Directory (1,800 CBSE Students)</h2>
        ${canEdit ? `<button class="btn btn-primary" onclick="openAddStudentModal()">+ Add Student</button>` : ""}
      </div>
      <div class="filter-bar">
        <input id="st-search" type="text" placeholder="Search ID, name, guardian, mobile..." onkeydown="if(event.key==='Enter'){state.studentsPage=1;fetchStudents();}"/>
        <select id="st-class" onchange="state.studentsPage=1;fetchStudents()">
          <option value="">All Classes</option>
          ${["I","II","III","IV","V","VI","VII","VIII","IX","X","XI","XII"].map((c) => `<option value="${c}">Class ${c}</option>`).join("")}
        </select>
        <select id="st-section" onchange="state.studentsPage=1;fetchStudents()">
          <option value="">All Sections</option>
          ${["A","B","C","D"].map((s) => `<option value="${s}">Section ${s}</option>`).join("")}
        </select>
        <select id="st-status" onchange="state.studentsPage=1;fetchStudents()">
          <option value="">All Fee Statuses</option>
          <option value="PAID">PAID</option>
          <option value="UNPAID">UNPAID (All)</option>
          <option value="OVERDUE">OVERDUE</option>
          <option value="PARTIAL">PARTIAL</option>
        </select>
        <button class="btn btn-blue" onclick="state.studentsPage=1;fetchStudents()">Search</button>
      </div>
      <div id="students-table-area">Loading students...</div>
    </div>
  `;
  fetchStudents();
}

async function fetchStudents() {
  const search = document.getElementById("st-search")?.value || "";
  const cls = document.getElementById("st-class")?.value || "";
  const sec = document.getElementById("st-section")?.value || "";
  const st = document.getElementById("st-status")?.value || "";
  const canEdit = ["super_admin", "accounts_officer"].includes(state.user.role);

  const area = document.getElementById("students-table-area");
  try {
    const q = new URLSearchParams({
      search, class_name: cls, section: sec, payment_status: st,
      page: String(state.studentsPage), page_size: "20",
    });
    const data = await api(`/api/students?${q}`);
    area.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Student ID</th>
              <th>Name</th>
              <th>Class</th>
              <th>Guardian &amp; Contact</th>
              <th>Fee Structure</th>
              <th>Pending</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            ${data.items.map((s) => `
              <tr>
                <td><code>${esc(s.student_code)}</code></td>
                <td><strong>${esc(s.full_name)}</strong><br/><small style="color:var(--slate-500)">Roll #${s.roll_number}</small></td>
                <td>${esc(s.class_name)}-${esc(s.section)}</td>
                <td>${esc(s.guardian_name)}<br/><small>${esc(s.phone_number)} (${esc(s.preferred_channel)})</small></td>
                <td><small>${esc(s.assigned_fee_structure || "Not Assigned")}</small></td>
                <td><strong>${formatINR(s.pending_amount)}</strong></td>
                <td>${statusBadge(s.payment_status)}</td>
                <td style="white-space:nowrap;">
                  <button class="btn btn-outline btn-sm" onclick="viewStudentModal(${s.id})">View</button>
                  ${canEdit ? `
                    <button class="btn btn-outline btn-sm" onclick="openEditStudentModal(${s.id})">Edit</button>
                    <button class="btn btn-danger btn-sm" onclick="deactivateStudent(${s.id}, '${esc(s.full_name)}')">Deactivate</button>
                  ` : ""}
                </td>
              </tr>
            `).join("") || `<tr><td colspan="8">No matching students found.</td></tr>`}
          </tbody>
        </table>
      </div>
      <div class="pagination">
        <span>Showing page ${data.page} of ${data.total_pages} (${data.total.toLocaleString("en-IN")} students)</span>
        <div style="display:flex; gap:6px;">
          <button class="btn btn-outline btn-sm" ${data.page <= 1 ? "disabled" : ""} onclick="state.studentsPage--;fetchStudents()">Previous</button>
          <button class="btn btn-outline btn-sm" ${data.page >= data.total_pages ? "disabled" : ""} onclick="state.studentsPage++;fetchStudents()">Next</button>
        </div>
      </div>
    `;
  } catch (err) {
    area.innerHTML = `<div class="alert-banner alert-error">${esc(err.message)}</div>`;
  }
}

function openAddStudentModal() {
  openModal(`
    <div class="modal-header">
      <h3>Add New Student</h3>
      <button class="btn btn-outline btn-sm" onclick="closeModal()">Close</button>
    </div>
    <form id="add-student-form">
      <div class="form-grid">
        <div><label>Student Full Name *</label><input name="full_name" required placeholder="e.g. Aarav Verma" /></div>
        <div><label>Class *</label>
          <select name="class_name">${["I","II","III","IV","V","VI","VII","VIII","IX","X","XI","XII"].map((c) => `<option value="${c}">Class ${c}</option>`).join("")}</select>
        </div>
        <div><label>Section *</label>
          <select name="section"><option value="A">A</option><option value="B">B</option><option value="C">C</option><option value="D">D</option></select>
        </div>
        <div><label>Roll Number *</label><input name="roll_number" type="number" min="1" max="200" value="51" required /></div>
        <div><label>Guardian Name *</label><input name="guardian_name" required placeholder="e.g. Suresh Verma" /></div>
        <div><label>Parent Mobile (+91) *</label><input name="phone_number" required placeholder="9876543210" /></div>
        <div><label>Parent Device Type</label>
          <select name="device_type"><option value="SMARTPHONE">Smartphone (App/Web)</option><option value="BASIC_PHONE">Basic Phone (SMS)</option></select>
        </div>
        <div><label>Preferred Alert Channel</label>
          <select name="preferred_channel"><option value="APP_WEB">App / Web Portal</option><option value="SMS">SMS (Basic Phone)</option></select>
        </div>
      </div>
      <div style="margin-top:12px;">
        <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
          <input type="checkbox" name="consent_granted" checked style="width:auto;" />
          DPDP Act Parental Consent Confirmed (Fee Processing, Digital Receipts &amp; School Notices)
        </label>
      </div>
      <div style="margin-top:16px;display:flex;justify-content:flex-end;gap:8px;">
        <button type="button" class="btn btn-outline" onclick="closeModal()">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Student &amp; Assign Term Fee</button>
      </div>
    </form>
  `);
  document.getElementById("add-student-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await api("/api/students", {
        method: "POST",
        body: {
          full_name: fd.get("full_name"),
          class_name: fd.get("class_name"),
          section: fd.get("section"),
          roll_number: Number(fd.get("roll_number")),
          guardian_name: fd.get("guardian_name"),
          phone_number: fd.get("phone_number"),
          device_type: fd.get("device_type"),
          preferred_channel: fd.get("preferred_channel"),
          consent_granted: Boolean(fd.get("consent_granted")),
          assign_current_term_fee: true,
        },
      });
      closeModal();
      toast(`Created ${res.student_code}`, "success");
      fetchStudents();
    } catch (err) {
      toast(err.message, "error");
    }
  });
}

async function openEditStudentModal(studentId) {
  try {
    const data = await api(`/api/students/${studentId}`);
    const s = data.student;
    openModal(`
      <div class="modal-header">
        <h3>Edit Student — ${esc(s.student_code)}</h3>
        <button class="btn btn-outline btn-sm" onclick="closeModal()">Close</button>
      </div>
      <form id="edit-student-form">
        <div class="form-grid">
          <div><label>Student Name</label><input name="full_name" value="${esc(s.full_name)}" required /></div>
          <div><label>Class</label>
            <select name="class_name">${["I","II","III","IV","V","VI","VII","VIII","IX","X","XI","XII"].map((c) => `<option value="${c}" ${c===s.class_name?"selected":""}>Class ${c}</option>`).join("")}</select>
          </div>
          <div><label>Section</label>
            <select name="section">${["A","B","C","D"].map((sec) => `<option value="${sec}" ${sec===s.section?"selected":""}>${sec}</option>`).join("")}</select>
          </div>
          <div><label>Roll Number</label><input name="roll_number" type="number" value="${s.roll_number}" required /></div>
          <div><label>Guardian Name</label><input name="guardian_name" value="${esc(s.guardian_name)}" required /></div>
          <div><label>Guardian Phone</label><input name="phone_number" value="${esc(s.phone_number)}" required /></div>
          <div><label>Preferred Channel</label>
            <select name="preferred_channel">
              <option value="APP_WEB" ${s.preferred_channel==="APP_WEB"?"selected":""}>APP_WEB</option>
              <option value="SMS" ${s.preferred_channel==="SMS"?"selected":""}>SMS</option>
            </select>
          </div>
          <div><label>Device Type</label>
            <select name="device_type">
              <option value="SMARTPHONE" ${s.device_type==="SMARTPHONE"?"selected":""}>SMARTPHONE</option>
              <option value="BASIC_PHONE" ${s.device_type==="BASIC_PHONE"?"selected":""}>BASIC_PHONE</option>
            </select>
          </div>
        </div>
        <div style="margin-top:16px;display:flex;justify-content:flex-end;gap:8px;">
          <button type="button" class="btn btn-outline" onclick="closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Changes</button>
        </div>
      </form>
    `);
    document.getElementById("edit-student-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await api(`/api/students/${studentId}`, {
          method: "PUT",
          body: {
            full_name: fd.get("full_name"),
            class_name: fd.get("class_name"),
            section: fd.get("section"),
            roll_number: Number(fd.get("roll_number")),
            guardian_name: fd.get("guardian_name"),
            phone_number: fd.get("phone_number"),
            preferred_channel: fd.get("preferred_channel"),
            device_type: fd.get("device_type"),
          },
        });
        closeModal();
        toast("Student record updated.", "success");
        fetchStudents();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  } catch (err) {
    toast(err.message, "error");
  }
}

async function deactivateStudent(studentId, name) {
  if (!confirm(`Deactivate student record for ${name}? Financial audit history will be preserved.`)) return;
  try {
    await api(`/api/students/${studentId}`, { method: "DELETE" });
    toast("Student deactivated.", "success");
    fetchStudents();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function viewStudentModal(studentId) {
  try {
    const data = await api(`/api/students/${studentId}`);
    const s = data.student;
    openModal(`
      <div class="modal-header">
        <h3>${esc(s.full_name)} (${esc(s.student_code)})</h3>
        <button class="btn btn-outline btn-sm" onclick="closeModal()">Close</button>
      </div>
      <p><strong>Class:</strong> ${esc(s.class_name)}-${esc(s.section)} (Roll #${s.roll_number}) | <strong>Guardian:</strong> ${esc(s.guardian_name)} (${esc(s.phone_number)})</p>
      <h4>Term Fee Assignments</h4>
      <div class="table-wrap" style="margin-bottom:12px;">
        <table>
          <thead><tr><th>Term</th><th>Net</th><th>Paid</th><th>Pending</th><th>Status</th></tr></thead>
          <tbody>
            ${data.fee_assignments.map((fa) => `
              <tr>
                <td>${esc(fa.term_name)} (${esc(fa.academic_year)})</td>
                <td>${formatINR(fa.net_payable)}</td>
                <td>${formatINR(fa.amount_paid)}</td>
                <td>${formatINR(fa.pending_amount)}</td>
                <td>${statusBadge(fa.status)}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
      <h4>DPDP Act Consent Records</h4>
      <div>
        ${data.consents.map((c) => `
          <div style="display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--slate-100);font-size:12.5px;">
            <span><strong>${esc(c.purpose)}</strong> (${esc(c.consent_version)})</span>
            <span>${c.consent_granted ? statusBadge("GRANTED") : statusBadge("PENDING")}</span>
          </div>
        `).join("")}
      </div>
    `);
  } catch (err) {
    toast(err.message, "error");
  }
}

/* ==================== TAB 3: FEE & UPI MANAGEMENT ==================== */

function loadFeesTab() {
  const el = document.getElementById("tab-content");
  el.innerHTML = `
    <div class="sub-tabs">
      <button class="sub-tab ${state.feeSubTab==="dues"?"active":""}" onclick="state.feeSubTab='dues';loadFeesTab()">Student Fee Dues &amp; UPI Payment</button>
      <button class="sub-tab ${state.feeSubTab==="structures"?"active":""}" onclick="state.feeSubTab='structures';loadFeesTab()">Fee Structures &amp; Assignment</button>
      <button class="sub-tab ${state.feeSubTab==="history"?"active":""}" onclick="state.feeSubTab='history';loadFeesTab()">Payment History &amp; Receipts</button>
    </div>
    <div id="fee-sub-content"></div>
  `;
  if (state.feeSubTab === "dues") renderFeeDuesSubtab();
  else if (state.feeSubTab === "structures") renderFeeStructuresSubtab();
  else renderPaymentHistorySubtab();
}

function renderFeeDuesSubtab() {
  const box = document.getElementById("fee-sub-content");
  box.innerHTML = `
    <div class="card">
      <div class="card-header">
        <h2 class="card-title">Student-Wise Fee Dues &amp; Sandbox UPI Collection</h2>
      </div>
      <div class="filter-bar">
        <input id="due-search" type="text" placeholder="Search Student ID, Name, Phone..." onkeydown="if(event.key==='Enter'){state.duesPage=1;fetchFeeDues();}"/>
        <select id="due-term" onchange="state.duesPage=1;fetchFeeDues()">
          <option value="Term 2" selected>Term 2 (Current)</option>
          <option value="Term 1">Term 1</option>
          <option value="">All Terms</option>
        </select>
        <select id="due-class" onchange="state.duesPage=1;fetchFeeDues()">
          <option value="">All Classes</option>
          ${["I","II","III","IV","V","VI","VII","VIII","IX","X","XI","XII"].map((c) => `<option value="${c}">Class ${c}</option>`).join("")}
        </select>
        <select id="due-status" onchange="state.duesPage=1;fetchFeeDues()">
          <option value="UNPAID">Unpaid / Overdue</option>
          <option value="">All Statuses</option>
          <option value="PAID">Paid</option>
          <option value="OVERDUE">Overdue Only</option>
          <option value="PARTIAL">Partial Only</option>
        </select>
        <button class="btn btn-blue" onclick="state.duesPage=1;fetchFeeDues()">Filter</button>
      </div>
      <div id="dues-table-area">Loading fee dues...</div>
    </div>
  `;
  fetchFeeDues();
}

async function fetchFeeDues() {
  const canPay = ["super_admin", "accounts_officer"].includes(state.user.role);
  const q = new URLSearchParams({
    search: document.getElementById("due-search")?.value || "",
    term_name: document.getElementById("due-term")?.value || "",
    class_name: document.getElementById("due-class")?.value || "",
    status_filter: document.getElementById("due-status")?.value || "",
    page: String(state.duesPage),
    page_size: "20",
  });
  const area = document.getElementById("dues-table-area");
  try {
    const data = await api(`/api/fees/dues?${q}`);
    area.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Student</th>
              <th>Class</th>
              <th>Term</th>
              <th>Net Fee</th>
              <th>Paid</th>
              <th>Pending</th>
              <th>Due Date</th>
              <th>Status</th>
              <th>Collect</th>
            </tr>
          </thead>
          <tbody>
            ${data.items.map((r) => `
              <tr>
                <td><strong>${esc(r.student_name)}</strong><br/><small><code>${esc(r.student_code)}</code> • ${esc(r.phone_number)}</small></td>
                <td>${esc(r.class_name)}-${esc(r.section)}</td>
                <td>${esc(r.term_name)}</td>
                <td>${formatINR(r.net_payable)}</td>
                <td>${formatINR(r.amount_paid)}</td>
                <td><strong>${formatINR(r.pending_amount)}</strong></td>
                <td>${esc(r.due_date)}${r.days_overdue > 0 && r.pending_amount > 0 ? `<br/><small style="color:var(--rose-600)">${r.days_overdue}d overdue</small>` : ""}</td>
                <td>${statusBadge(r.status)}</td>
                <td style="white-space:nowrap;">
                  ${r.pending_amount > 0 && canPay ? `
                    <button class="btn btn-blue btn-sm" onclick="openUpiDemoModal(${r.fee_assignment_id}, ${r.pending_amount}, '${esc(r.student_name)}', '${esc(r.student_code)}', false)">UPI Demo</button>
                    <button class="btn btn-outline btn-sm" onclick="openCounterPayModal(${r.fee_assignment_id}, ${r.pending_amount}, '${esc(r.student_name)}')">Cash/Cheque</button>
                  ` : `<span style="color:var(--emerald-600);font-weight:600;">Settled</span>`}
                </td>
              </tr>
            `).join("") || `<tr><td colspan="9">No records match filters.</td></tr>`}
          </tbody>
        </table>
      </div>
      <div class="pagination">
        <span>Page ${data.page} of ${data.total_pages} (${data.total.toLocaleString("en-IN")} records)</span>
        <div style="display:flex;gap:6px;">
          <button class="btn btn-outline btn-sm" ${data.page<=1?"disabled":""} onclick="state.duesPage--;fetchFeeDues()">Previous</button>
          <button class="btn btn-outline btn-sm" ${data.page>=data.total_pages?"disabled":""} onclick="state.duesPage++;fetchFeeDues()">Next</button>
        </div>
      </div>
    `;
  } catch (err) {
    area.innerHTML = `<div class="alert-banner alert-error">${esc(err.message)}</div>`;
  }
}

async function openUpiDemoModal(feeAssignmentId, pendingAmount, studentName, studentCode, isParentMode) {
  openModal(`
    <div class="modal-header">
      <h3>Sandbox UPI Payment — ${esc(studentName)} (${esc(studentCode)})</h3>
      <button class="btn btn-outline btn-sm" onclick="closeModal()">Close</button>
    </div>
    <div class="alert-banner alert-warn">
      <strong>SANDBOX / DEMO PAYMENT MECHANISM:</strong> Generates a student-specific UPI link &amp; QR code.
      Payments stay <strong>PENDING</strong> until explicitly confirmed via the demo gateway controls below.
    </div>
    <form id="upi-init-form">
      <div class="form-grid">
        <div>
          <label>Amount to Pay (INR) — Pending: ${formatINRExact(pendingAmount)}</label>
          <input id="upi-amt" type="number" step="0.01" min="1" max="${pendingAmount}" value="${pendingAmount}" required />
        </div>
        <div>
          <label>UPI Channel</label>
          <select id="upi-method">
            <option value="UPI_QR">UPI QR Code Scan (Demo)</option>
            <option value="UPI_DEMO">UPI Deep Link / Intent (Demo)</option>
          </select>
        </div>
      </div>
      <div style="margin-top:12px;">
        <button type="submit" class="btn btn-blue" style="width:100%;">Generate Student UPI Link &amp; QR Code</button>
      </div>
    </form>
    <div id="upi-stage" style="margin-top:14px;"></div>
  `);

  document.getElementById("upi-init-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const stage = document.getElementById("upi-stage");
    stage.innerHTML = "Generating UPI link and QR code...";
    const endpointInit = isParentMode ? "/api/parent/payments/initiate" : "/api/payments/initiate";
    const endpointConfirm = isParentMode ? "/api/parent/payments/confirm" : "/api/payments/confirm";

    try {
      const init = await api(endpointInit, {
        method: "POST",
        body: {
          fee_assignment_id: feeAssignmentId,
          amount: Number(document.getElementById("upi-amt").value),
          payment_method: document.getElementById("upi-method").value,
        },
      });

      stage.innerHTML = `
        <div class="card" style="background:var(--slate-50);">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <strong>Payment Reference: <code>${esc(init.payment_reference)}</code></strong>
            ${statusBadge(init.status)}
          </div>
          <p style="font-size:12px;color:var(--slate-500);margin:6px 0;">${esc(init.sandbox_notice)}</p>
          <div class="qr-box">
            <img src="${init.qr_image_base64}" alt="Sandbox UPI QR Code" />
            <div style="font-size:12px;margin-top:6px;"><strong>VPA:</strong> <code>${esc(init.upi_vpa)}</code> | <strong>Amount:</strong> ${formatINRExact(init.amount)}</div>
            <div style="margin-top:8px;">
              <a href="${esc(init.upi_intent_url)}" class="btn btn-outline btn-sm">Open UPI Intent URI</a>
            </div>
          </div>
          <div style="font-size:12.5px;font-weight:700;margin-bottom:8px;">Demo Gateway Confirmation Simulation:</div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button type="button" class="btn btn-success" style="flex:1;" id="btn-sim-ok">Confirm Payment Success</button>
            <button type="button" class="btn btn-danger btn-sm" id="btn-sim-fail">Simulate Failure</button>
            <button type="button" class="btn btn-outline btn-sm" id="btn-sim-cancel">Cancel</button>
          </div>
        </div>
      `;

      const handleConfirm = async (outcome) => {
        try {
          const conf = await api(endpointConfirm, {
            method: "POST",
            body: { payment_reference: init.payment_reference, outcome },
          });
          if (outcome === "SUCCESS" && conf.receipt) {
            const rcpt = conf.receipt.receipt_number;
            stage.innerHTML = `
              <div class="alert-banner alert-success">
                <strong>Payment Confirmed!</strong> Official digital receipt generated automatically.<br/>
                Receipt Number: <strong>${esc(rcpt)}</strong> | Remaining Pending: ${formatINRExact(conf.updated_pending_amount)}
              </div>
              <div style="display:flex;gap:8px;">
                <a href="/api/receipts/${esc(rcpt)}/pdf" target="_blank" class="btn btn-primary" style="flex:1;">Download PDF Receipt</a>
                <button type="button" class="btn btn-outline" onclick="viewReceiptModal('${esc(rcpt)}')">View Digital Receipt</button>
              </div>
            `;
            toast(`Receipt ${rcpt} generated!`, "success");
          } else {
            stage.innerHTML = `<div class="alert-banner alert-warn">${esc(conf.message)}</div>`;
            toast(`Payment marked ${outcome}`, "info");
          }
          if (isParentMode) {
            document.getElementById("parent-lookup-form").dispatchEvent(new Event("submit"));
          } else if (state.activeTab === "fees") {
            fetchFeeDues();
          } else if (state.activeTab === "dashboard") {
            loadDashboard();
          }
        } catch (err) {
          toast(err.message, "error");
        }
      };

      document.getElementById("btn-sim-ok").onclick = () => handleConfirm("SUCCESS");
      document.getElementById("btn-sim-fail").onclick = () => handleConfirm("FAILED");
      document.getElementById("btn-sim-cancel").onclick = () => handleConfirm("CANCELLED");
    } catch (err) {
      stage.innerHTML = `<div class="alert-banner alert-error">${esc(err.message)}</div>`;
    }
  });
}

function openCounterPayModal(feeAssignmentId, pendingAmount, studentName) {
  openModal(`
    <div class="modal-header">
      <h3>Record Office Counter Payment — ${esc(studentName)}</h3>
      <button class="btn btn-outline btn-sm" onclick="closeModal()">Close</button>
    </div>
    <form id="counter-pay-form">
      <div style="margin-bottom:10px;">
        <label>Amount Received (INR)</label>
        <input name="amount" type="number" step="0.01" min="1" max="${pendingAmount}" value="${pendingAmount}" required />
      </div>
      <div style="margin-bottom:10px;">
        <label>Payment Method</label>
        <select name="payment_method">
          <option value="CASH">Cash (Office Counter)</option>
          <option value="CHEQUE">Cheque</option>
          <option value="BANK_TRANSFER">Bank Transfer / NEFT</option>
        </select>
      </div>
      <div style="margin-bottom:14px;">
        <label>Cheque / Bank Reference Note</label>
        <input name="reference_note" placeholder="e.g. CHQ-44521 or Counter Slip #12" />
      </div>
      <button type="submit" class="btn btn-success" style="width:100%;">Confirm Counter Payment &amp; Issue Receipt</button>
    </form>
  `);
  document.getElementById("counter-pay-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await api("/api/payments/counter", {
        method: "POST",
        body: {
          fee_assignment_id: feeAssignmentId,
          amount: Number(fd.get("amount")),
          payment_method: fd.get("payment_method"),
          reference_note: fd.get("reference_note"),
        },
      });
      toast(`Receipt ${res.receipt.receipt_number} issued`, "success");
      viewReceiptModal(res.receipt.receipt_number);
      fetchFeeDues();
    } catch (err) {
      toast(err.message, "error");
    }
  });
}

async function viewReceiptModal(receiptNumber) {
  try {
    const data = await api(`/api/receipts/${encodeURIComponent(receiptNumber)}`);
    const r = data.receipt;
    openModal(`
      <div class="modal-header">
        <h3>Official Fee Receipt — ${esc(r.receipt_number)}</h3>
        <button class="btn btn-outline btn-sm" onclick="closeModal()">Close</button>
      </div>
      <div style="border:1px solid var(--slate-300); border-radius:10px; padding:16px; background:var(--slate-50);">
        <div style="display:flex;justify-content:space-between;align-items:start;border-bottom:1px solid var(--slate-200);padding-bottom:10px;margin-bottom:12px;">
          <div>
            <strong style="font-size:15px;color:var(--navy-900);">Vidya Bharati Public School (CBSE Demo)</strong>
            <div style="font-size:12px;color:var(--slate-500);">Digital Fee Receipt (${esc(r.gateway_mode)})</div>
          </div>
          <span class="badge badge-paid">${esc(r.receipt_number)}</span>
        </div>
        <div class="form-grid" style="font-size:13px;">
          <div><strong>Student:</strong> ${esc(r.student_name)} (${esc(r.student_code)})</div>
          <div><strong>Class:</strong> ${esc(r.class_name)}-${esc(r.section)} (Roll #${r.roll_number})</div>
          <div><strong>Guardian:</strong> ${esc(r.guardian_name)}</div>
          <div><strong>Mobile:</strong> ${esc(r.phone_number)}</div>
          <div><strong>Term:</strong> ${esc(r.term_name)} (${esc(r.academic_year)})</div>
          <div><strong>Issued At:</strong> ${esc(r.issued_at)}</div>
          <div><strong>Method:</strong> ${esc(r.payment_method)}</div>
          <div><strong>Txn Ref:</strong> <code>${esc(r.transaction_reference)}</code></div>
        </div>
        <div style="margin-top:12px;padding:10px;background:var(--emerald-50);border:1px solid #a7f3d0;border-radius:8px;display:flex;justify-content:space-between;align-items:center;">
          <strong>Amount Paid:</strong>
          <strong style="font-size:18px;color:var(--emerald-600);">${formatINRExact(r.amount_paid)}</strong>
        </div>
      </div>
      <div style="margin-top:14px;display:flex;justify-content:flex-end;gap:8px;">
        <a href="/api/receipts/${esc(r.receipt_number)}/pdf" target="_blank" class="btn btn-primary">Download PDF Receipt</a>
      </div>
    `);
  } catch (err) {
    toast(err.message, "error");
  }
}

async function renderFeeStructuresSubtab() {
  const box = document.getElementById("fee-sub-content");
  const canEdit = ["super_admin", "accounts_officer"].includes(state.user.role);
  try {
    const data = await api("/api/fees/structures");
    box.innerHTML = `
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Configured CBSE Term Fee Structures</h2>
          ${canEdit ? `<button class="btn btn-primary" onclick="openAddFeeStructureModal()">+ Configure Term Fee</button>` : ""}
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Structure Name</th><th>Term</th><th>Class Group</th><th>Tuition</th><th>Activity/Lab/Exam</th><th>Total Fee</th><th>Due Date</th><th>Assigned</th><th>Action</th></tr>
            </thead>
            <tbody>
              ${data.items.map((fs) => `
                <tr>
                  <td><strong>${esc(fs.name)}</strong></td>
                  <td>${esc(fs.term_name)} (${esc(fs.academic_year)})</td>
                  <td>${esc(fs.class_group)}</td>
                  <td>${formatINR(fs.tuition_fee)}</td>
                  <td>${formatINR(fs.activity_fee + fs.lab_library_fee + fs.exam_fee)}</td>
                  <td><strong>${formatINR(fs.total_amount)}</strong></td>
                  <td>${esc(fs.due_date)}</td>
                  <td>${fs.assigned_count} students</td>
                  <td>
                    ${canEdit ? `<button class="btn btn-blue btn-sm" onclick="bulkAssignFee(${fs.id}, '${esc(fs.name)}')">Bulk Assign</button>` : "-"}
                  </td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;
  } catch (err) {
    box.innerHTML = `<div class="alert-banner alert-error">${esc(err.message)}</div>`;
  }
}

function openAddFeeStructureModal() {
  openModal(`
    <div class="modal-header">
      <h3>Configure New Term Fee Structure</h3>
      <button class="btn btn-outline btn-sm" onclick="closeModal()">Close</button>
    </div>
    <form id="fs-create-form">
      <div class="form-grid">
        <div><label>Structure Name</label><input name="name" required placeholder="AY 2026-27 Term 3 - Primary (I-V)" /></div>
        <div><label>Academic Year</label><input name="academic_year" value="2026-27" required /></div>
        <div><label>Term</label>
          <select name="term_name"><option>Term 3</option><option>Term 2</option><option>Term 1</option><option>Annual</option></select>
        </div>
        <div><label>Class Group</label>
          <select name="class_group">
            <option>Primary (I-V)</option>
            <option>Middle (VI-VIII)</option>
            <option>Secondary (IX-X)</option>
            <option>Senior Secondary (XI-XII)</option>
          </select>
        </div>
        <div><label>Tuition Fee (INR)</label><input name="tuition_fee" type="number" value="9500" required /></div>
        <div><label>Activity Fee (INR)</label><input name="activity_fee" type="number" value="1500" required /></div>
        <div><label>Lab / Library Fee (INR)</label><input name="lab_library_fee" type="number" value="800" required /></div>
        <div><label>Exam Fee (INR)</label><input name="exam_fee" type="number" value="700" required /></div>
        <div><label>Due Date</label><input name="due_date" type="date" value="2027-02-15" required /></div>
        <div><label>Late Fee (INR)</label><input name="late_fee_amount" type="number" value="250" required /></div>
      </div>
      <div style="margin-top:16px;display:flex;justify-content:flex-end;gap:8px;">
        <button type="button" class="btn btn-outline" onclick="closeModal()">Cancel</button>
        <button type="submit" class="btn btn-primary">Create Fee Structure</button>
      </div>
    </form>
  `);
  document.getElementById("fs-create-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api("/api/fees/structures", {
        method: "POST",
        body: {
          name: fd.get("name"),
          academic_year: fd.get("academic_year"),
          term_name: fd.get("term_name"),
          class_group: fd.get("class_group"),
          tuition_fee: Number(fd.get("tuition_fee")),
          activity_fee: Number(fd.get("activity_fee")),
          lab_library_fee: Number(fd.get("lab_library_fee")),
          exam_fee: Number(fd.get("exam_fee")),
          due_date: fd.get("due_date"),
          late_fee_amount: Number(fd.get("late_fee_amount")),
        },
      });
      closeModal();
      toast("Fee structure created.", "success");
      renderFeeStructuresSubtab();
    } catch (err) {
      toast(err.message, "error");
    }
  });
}

async function bulkAssignFee(fsId, name) {
  if (!confirm(`Assign "${name}" to all active students in its class group (duplicates skipped)?`)) return;
  try {
    const res = await api("/api/fees/assign", { method: "POST", body: { fee_structure_id: fsId } });
    toast(res.message, "success");
    renderFeeStructuresSubtab();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function renderPaymentHistorySubtab() {
  const box = document.getElementById("fee-sub-content");
  box.innerHTML = `
    <div class="card">
      <div class="card-header"><h2 class="card-title">Complete Fee Payment History</h2></div>
      <div class="filter-bar">
        <input id="hist-search" type="text" placeholder="Search Ref, Receipt, Student..." onkeydown="if(event.key==='Enter'){state.historyPage=1;fetchPaymentHistory();}"/>
        <select id="hist-method" onchange="state.historyPage=1;fetchPaymentHistory()">
          <option value="">All Methods</option>
          <option value="UPI_DEMO">UPI_DEMO</option>
          <option value="UPI_QR">UPI_QR</option>
          <option value="CASH">CASH</option>
          <option value="CHEQUE">CHEQUE</option>
          <option value="BANK_TRANSFER">BANK_TRANSFER</option>
        </select>
        <select id="hist-status" onchange="state.historyPage=1;fetchPaymentHistory()">
          <option value="">All Statuses</option>
          <option value="SUCCESS">SUCCESS</option>
          <option value="PENDING">PENDING</option>
          <option value="FAILED">FAILED</option>
        </select>
        <button class="btn btn-blue" onclick="state.historyPage=1;fetchPaymentHistory()">Search</button>
      </div>
      <div id="hist-table-area">Loading payment history...</div>
    </div>
  `;
  fetchPaymentHistory();
}

async function fetchPaymentHistory() {
  const q = new URLSearchParams({
    search: document.getElementById("hist-search")?.value || "",
    payment_method: document.getElementById("hist-method")?.value || "",
    status_filter: document.getElementById("hist-status")?.value || "",
    page: String(state.historyPage),
    page_size: "20",
  });
  const area = document.getElementById("hist-table-area");
  try {
    const data = await api(`/api/fees/history?${q}`);
    area.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead>
            <tr><th>Payment Ref</th><th>Student</th><th>Term</th><th>Amount</th><th>Method</th><th>Date</th><th>Status</th><th>Receipt</th></tr>
          </thead>
          <tbody>
            ${data.items.map((p) => `
              <tr>
                <td><code>${esc(p.payment_reference)}</code></td>
                <td><strong>${esc(p.student_name)}</strong><br/><small>${esc(p.student_code)} (${esc(p.class_name)}-${esc(p.section)})</small></td>
                <td>${esc(p.term_name)}</td>
                <td><strong>${formatINRExact(p.amount)}</strong></td>
                <td>${esc(p.payment_method)}</td>
                <td><small>${esc(p.confirmed_at || p.initiated_at)}</small></td>
                <td>${statusBadge(p.status)}</td>
                <td>
                  ${p.receipt_number
                    ? `<button class="btn btn-outline btn-sm" onclick="viewReceiptModal('${esc(p.receipt_number)}')">View / PDF</button>`
                    : "-"}
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
      <div class="pagination">
        <span>Page ${data.page} of ${data.total_pages} (${data.total.toLocaleString("en-IN")} payments)</span>
        <div style="display:flex;gap:6px;">
          <button class="btn btn-outline btn-sm" ${data.page<=1?"disabled":""} onclick="state.historyPage--;fetchPaymentHistory()">Previous</button>
          <button class="btn btn-outline btn-sm" ${data.page>=data.total_pages?"disabled":""} onclick="state.historyPage++;fetchPaymentHistory()">Next</button>
        </div>
      </div>
    `;
  } catch (err) {
    area.innerHTML = `<div class="alert-banner alert-error">${esc(err.message)}</div>`;
  }
}

/* ==================== TAB 4: UNPAID FEE REPORT ==================== */

function loadUnpaidTab() {
  const el = document.getElementById("tab-content");
  el.innerHTML = `
    <div class="card">
      <div class="card-header">
        <h2 class="card-title">Unpaid &amp; Overdue Fee Office Report</h2>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="btn btn-outline btn-sm" onclick="exportUnpaid('csv')">Export CSV</button>
          <button class="btn btn-outline btn-sm" onclick="exportUnpaid('pdf')">Export PDF</button>
          <button class="btn btn-primary btn-sm" onclick="quickUnpaidReminder()">Send Fee Reminder to Unpaid</button>
        </div>
      </div>
      <div id="unpaid-summary-bar" class="alert-banner alert-info">Loading report summary...</div>
      <div class="filter-bar">
        <input id="up-search" type="text" placeholder="Search Student ID, Name, Phone..." onkeydown="if(event.key==='Enter'){state.unpaidPage=1;fetchUnpaidReport();}"/>
        <select id="up-class" onchange="state.unpaidPage=1;fetchUnpaidReport()">
          <option value="">All Classes</option>
          ${["I","II","III","IV","V","VI","VII","VIII","IX","X","XI","XII"].map((c) => `<option value="${c}">Class ${c}</option>`).join("")}
        </select>
        <select id="up-status" onchange="state.unpaidPage=1;fetchUnpaidReport()">
          <option value="">All Unpaid Statuses</option>
          <option value="OVERDUE">OVERDUE</option>
          <option value="PARTIAL">PARTIAL</option>
          <option value="PENDING">PENDING</option>
        </select>
        <select id="up-sort" onchange="state.unpaidPage=1;fetchUnpaidReport()">
          <option value="days_overdue">Sort: Days Overdue</option>
          <option value="pending_amount">Sort: Pending Amount</option>
          <option value="class_name">Sort: Class</option>
          <option value="student_name">Sort: Student Name</option>
        </select>
        <button class="btn btn-blue" onclick="state.unpaidPage=1;fetchUnpaidReport()">Apply</button>
      </div>
      <div id="unpaid-table-area">Loading report...</div>
    </div>
  `;
  fetchUnpaidReport();
}

function unpaidQueryParams() {
  return new URLSearchParams({
    search: document.getElementById("up-search")?.value || "",
    class_name: document.getElementById("up-class")?.value || "",
    status_filter: document.getElementById("up-status")?.value || "",
    sort_by: document.getElementById("up-sort")?.value || "days_overdue",
    sort_dir: "desc",
  });
}

function exportUnpaid(fmt) {
  const q = unpaidQueryParams();
  window.open(`/api/reports/unpaid/export/${fmt}?${q}`, "_blank");
}

async function fetchUnpaidReport() {
  const q = unpaidQueryParams();
  q.set("page", String(state.unpaidPage));
  q.set("page_size", "20");
  const area = document.getElementById("unpaid-table-area");
  try {
    const data = await api(`/api/reports/unpaid?${q}`);
    const s = data.summary;
    document.getElementById("unpaid-summary-bar").innerHTML =
      `<strong>Unpaid Records:</strong> ${s.total_unpaid_records.toLocaleString("en-IN")} | ` +
      `<strong>Overdue Accounts:</strong> ${s.overdue_records.toLocaleString("en-IN")} | ` +
      `<strong>Total Pending in Filter:</strong> ${formatINR(s.total_pending_amount)}`;

    area.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Student ID</th>
              <th>Student Name</th>
              <th>Class</th>
              <th>Parent Contact</th>
              <th>Total Fee</th>
              <th>Paid</th>
              <th>Pending</th>
              <th>Due Date</th>
              <th>Days Overdue</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            ${data.items.map((r) => `
              <tr>
                <td><code>${esc(r.student_code)}</code></td>
                <td><strong>${esc(r.student_name)}</strong><br/><small>${esc(r.guardian_name)}</small></td>
                <td>${esc(r.class_name)}-${esc(r.section)}</td>
                <td>${esc(r.phone_number)}<br/><small>${esc(r.preferred_channel)}</small></td>
                <td>${formatINR(r.net_payable)}</td>
                <td>${formatINR(r.amount_paid)}</td>
                <td><strong style="color:var(--rose-600);">${formatINR(r.pending_amount)}</strong></td>
                <td>${esc(r.due_date)}</td>
                <td><strong>${r.days_overdue} days</strong></td>
                <td>${statusBadge(r.status)}</td>
              </tr>
            `).join("") || `<tr><td colspan="10">No unpaid records found.</td></tr>`}
          </tbody>
        </table>
      </div>
      <div class="pagination">
        <span>Page ${data.page} of ${data.total_pages} (${data.total.toLocaleString("en-IN")} records)</span>
        <div style="display:flex;gap:6px;">
          <button class="btn btn-outline btn-sm" ${data.page<=1?"disabled":""} onclick="state.unpaidPage--;fetchUnpaidReport()">Previous</button>
          <button class="btn btn-outline btn-sm" ${data.page>=data.total_pages?"disabled":""} onclick="state.unpaidPage++;fetchUnpaidReport()">Next</button>
        </div>
      </div>
    `;
  } catch (err) {
    area.innerHTML = `<div class="alert-banner alert-error">${esc(err.message)}</div>`;
  }
}

async function quickUnpaidReminder() {
  if (!confirm("Send an instant Same-Day Fee Reminder (App/Web + Basic-Phone SMS) to all parents with unpaid dues?")) return;
  try {
    const res = await api("/api/notifications", {
      method: "POST",
      body: {
        title: "Urgent Term Fee Due Reminder",
        category: "FEE_REMINDER",
        message_body: "Dear Parent, your ward's term fee is pending. Please pay online via the Parent Portal UPI link or at the School Accounts Counter today.",
        target_type: "UNPAID_ONLY",
        channel_mode: "AUTO_HYBRID",
      },
    });
    toast(`Dispatched to ${res.total_dispatched} unpaid accounts (${res.sms_basic_phone_count} via SMS).`, "success");
  } catch (err) {
    toast(err.message, "error");
  }
}

/* ==================== TAB 5: PARENT COMMUNICATION ==================== */

async function loadNotificationsTab() {
  const el = document.getElementById("tab-content");
  el.innerHTML = `
    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Send Same-Day Parent Notice (Hybrid App + Basic-Phone SMS)</h2>
          <span class="badge badge-info">Mock SMS Gateway</span>
        </div>
        <form id="send-notice-form">
          <div class="form-grid" style="margin-bottom:10px;">
            <div>
              <label>Category</label>
              <select id="n-category" name="category" onchange="updateSmsPreview()">
                <option value="FEE_REMINDER">Fee Due Reminder</option>
                <option value="HOMEWORK">Homework Announcement</option>
                <option value="EXAM">Exam Notification</option>
                <option value="EVENT">School Event Announcement</option>
              </select>
            </div>
            <div>
              <label>Target Audience</label>
              <select id="n-target" name="target_type" onchange="toggleTargetClass()">
                <option value="ALL">All Parents (1,800 Students)</option>
                <option value="UNPAID_ONLY">Unpaid Fee Parents Only</option>
                <option value="CLASS">Specific Class</option>
              </select>
            </div>
            <div id="n-class-wrap" class="hidden">
              <label>Class</label>
              <select name="target_class">
                ${["I","II","III","IV","V","VI","VII","VIII","IX","X","XI","XII"].map((c) => `<option value="${c}">Class ${c}</option>`).join("")}
              </select>
            </div>
            <div>
              <label>Channel Routing</label>
              <select name="channel_mode">
                <option value="AUTO_HYBRID">Auto Hybrid (App for Smartphone, SMS for Basic Phone)</option>
                <option value="SMS_ONLY">Force SMS to All Parents</option>
                <option value="APP_WEB_ONLY">App / Web Portal Only</option>
              </select>
            </div>
          </div>
          <div style="margin-bottom:10px;">
            <label>Notice Title *</label>
            <input id="n-title" name="title" required placeholder="e.g. Pre-Board Exam Schedule Released" oninput="updateSmsPreview()" />
          </div>
          <div style="margin-bottom:10px;">
            <label>Full Portal Message *</label>
            <textarea id="n-body" name="message_body" rows="3" required placeholder="Enter detailed notice for parent portal..." oninput="updateSmsPreview()"></textarea>
          </div>
          <div style="margin-bottom:12px;">
            <label>Auto-Formatted Basic-Phone SMS Preview (max 160 chars)</label>
            <div id="sms-preview-box" class="sms-preview-box">[VIDYA CBSE] Type message above to preview basic-phone SMS...</div>
          </div>
          <button type="submit" class="btn btn-primary" style="width:100%;">Dispatch Same-Day Notice &amp; Track Delivery</button>
        </form>
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Same-Day Delivery &amp; Basic-Phone Strategy</h2>
        </div>
        <p style="color:var(--slate-700);font-size:13px;">
          Replaces informal class WhatsApp forwarding with audited, consent-aware school notices:
        </p>
        <ul style="padding-left:18px;font-size:13px;color:var(--slate-700);">
          <li><strong>Smartphone Parents (~76%):</strong> Receive structured rich notice + UPI link in Parent Portal.</li>
          <li><strong>Basic-Phone Parents (~24%):</strong> Automatically receive concise &le;160-character plain ASCII SMS.</li>
          <li><strong>DPDP Consent Enforcement:</strong> Respects guardian communication consent flags automatically.</li>
          <li><strong>Same-Day SLA:</strong> Every notice is stamped and tracked for same-day delivery confirmation.</li>
        </ul>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h2 class="card-title">Notification History &amp; Delivery Tracking</h2>
      </div>
      <div id="notif-history-area">Loading campaigns...</div>
    </div>
  `;

  document.getElementById("send-notice-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await api("/api/notifications", {
        method: "POST",
        body: {
          title: fd.get("title"),
          category: fd.get("category"),
          message_body: fd.get("message_body"),
          target_type: fd.get("target_type"),
          target_class: fd.get("target_type") === "CLASS" ? fd.get("target_class") : null,
          channel_mode: fd.get("channel_mode"),
        },
      });
      toast(`Sent to ${res.total_dispatched} recipients (${res.sms_basic_phone_count} SMS, ${res.app_web_count} App/Web)`, "success");
      e.target.reset();
      updateSmsPreview();
      fetchNotifications();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  fetchNotifications();
}

function toggleTargetClass() {
  const val = document.getElementById("n-target").value;
  document.getElementById("n-class-wrap").classList.toggle("hidden", val !== "CLASS");
}

function updateSmsPreview() {
  const cat = document.getElementById("n-category")?.value || "EVENT";
  const body = (document.getElementById("n-body")?.value || "").replace(/\s+/g, " ").trim();
  const map = {
    FEE_REMINDER: "[VIDYA CBSE] Fee Due:",
    PAYMENT_CONFIRMATION: "[VIDYA CBSE] Paid:",
    HOMEWORK: "[VIDYA CBSE] HW:",
    EXAM: "[VIDYA CBSE] Exam:",
    EVENT: "[VIDYA CBSE] Event:",
  };
  let text = `${map[cat] || "[VIDYA CBSE]"} ${body || "Your notice preview appears here."}`;
  if (text.length > 160) text = text.slice(0, 157) + "...";
  const box = document.getElementById("sms-preview-box");
  if (box) box.textContent = `${text} (${text.length}/160 chars)`;
}

async function fetchNotifications() {
  const area = document.getElementById("notif-history-area");
  try {
    const data = await api("/api/notifications");
    area.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead>
            <tr><th>Title &amp; SMS Format</th><th>Category</th><th>Target</th><th>Sent At</th><th>Delivered / Total</th><th>App vs SMS</th><th>Details</th></tr>
          </thead>
          <tbody>
            ${data.items.map((n) => `
              <tr>
                <td><strong>${esc(n.title)}</strong><br/><small style="color:var(--slate-500);">${esc(n.sms_body)}</small></td>
                <td><span class="badge badge-info">${esc(n.category)}</span></td>
                <td>${esc(n.target_type)}${n.target_class ? ` (${esc(n.target_class)})` : ""}</td>
                <td><small>${esc(n.created_at)}</small></td>
                <td><strong>${n.delivered_count}</strong> / ${n.total_recipients} ${n.failed_count > 0 ? `<small style="color:var(--rose-600);">(${n.failed_count} failed)</small>` : ""}</td>
                <td><small>App: ${n.app_web_count} | SMS: ${n.sms_basic_count}</small></td>
                <td><button class="btn btn-outline btn-sm" onclick="viewDeliveriesModal(${n.id})">Delivery Log</button></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
  } catch (err) {
    area.innerHTML = `<div class="alert-banner alert-error">${esc(err.message)}</div>`;
  }
}

async function viewDeliveriesModal(notifId) {
  try {
    const data = await api(`/api/notifications/${notifId}/deliveries?page_size=25`);
    openModal(`
      <div class="modal-header">
        <h3>Delivery Tracking — ${esc(data.notification.title)}</h3>
        <button class="btn btn-outline btn-sm" onclick="closeModal()">Close</button>
      </div>
      <p style="font-size:12.5px;color:var(--slate-500);">Showing ${data.items.length} of ${data.total} delivery logs (Provider: MOCK_SMS_PUSH_GATEWAY)</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Student</th><th>Phone</th><th>Channel</th><th>Status</th><th>Provider Msg ID</th></tr></thead>
          <tbody>
            ${data.items.map((d) => `
              <tr>
                <td>${esc(d.student_name)} (${esc(d.class_name)}-${esc(d.section)})</td>
                <td>${esc(d.phone_number)}</td>
                <td>${statusBadge(d.channel_used)}</td>
                <td>${statusBadge(d.status)}</td>
                <td><code>${esc(d.provider_msg_id)}</code></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `);
  } catch (err) {
    toast(err.message, "error");
  }
}

/* ==================== TAB 6: REPORTS & ANALYTICS ==================== */

async function loadAnalyticsTab() {
  const el = document.getElementById("tab-content");
  el.innerHTML = `<div class="card">Loading 7 school analytics reports...</div>`;
  try {
    const d = await api("/api/reports/analytics");
    el.innerHTML = `
      <div class="grid-even-2">
        <div class="card">
          <div class="card-header"><h2 class="card-title">1. Term Collection Report</h2></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Term</th><th>Paid / Unpaid</th><th>Collected</th><th>Outstanding</th></tr></thead>
              <tbody>
                ${d.term_collection_report.map((r) => `
                  <tr>
                    <td><strong>${esc(r.term_name)}</strong> (${esc(r.academic_year)})</td>
                    <td>${r.paid_count} / ${r.unpaid_count}</td>
                    <td><strong>${formatINR(r.total_collected)}</strong></td>
                    <td>${formatINR(r.total_outstanding)}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h2 class="card-title">2. Late Payment Report</h2></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Term</th><th>On Time</th><th>Paid Late</th><th>Overdue</th><th>Late/Overdue %</th></tr></thead>
              <tbody>
                ${d.late_payment_report.map((r) => `
                  <tr>
                    <td><strong>${esc(r.term_name)}</strong></td>
                    <td>${r.paid_on_time}</td>
                    <td>${r.paid_late}</td>
                    <td>${r.currently_overdue}</td>
                    <td><strong>${r.late_or_overdue_pct}%</strong></td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="grid-even-2">
        <div class="card">
          <div class="card-header"><h2 class="card-title">3. Outstanding Fee by Class Group</h2></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Class Group</th><th>Unpaid Assignments</th><th>Pending Amount</th></tr></thead>
              <tbody>
                ${d.outstanding_fee_report.map((r) => `
                  <tr><td><strong>${esc(r.class_group)}</strong></td><td>${r.unpaid_students}</td><td><strong>${formatINR(r.pending_amount)}</strong></td></tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h2 class="card-title">4. Payment Method &amp; 5. Notification Delivery</h2></div>
          ${renderMethodChartBars(d.payment_method_breakdown)}
          <hr style="border:none;border-top:1px solid var(--slate-200);margin:12px 0;" />
          <div style="display:flex;flex-wrap:wrap;gap:8px;">
            ${d.notification_delivery_report.map((n) => `
              <span class="badge badge-neutral">${esc(n.channel_used)} • ${esc(n.status)}: ${n.message_count.toLocaleString("en-IN")}</span>
            `).join("")}
          </div>
        </div>
      </div>

      <div class="grid-even-2">
        <div class="card">
          <div class="card-header"><h2 class="card-title">6. Class-wise Collection (All Terms)</h2></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Class</th><th>Students</th><th>Collected</th><th>Pending</th><th>Rate</th></tr></thead>
              <tbody>
                ${d.class_wise_collection.map((r) => `
                  <tr>
                    <td><strong>Class ${esc(r.class_name)}</strong></td>
                    <td>${r.students}</td>
                    <td>${formatINR(r.collected)}</td>
                    <td>${formatINR(r.pending)}</td>
                    <td><strong>${r.collection_rate_pct}%</strong></td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h2 class="card-title">7. Daily Collection Report (Recent Days)</h2></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Date</th><th>Transactions</th><th>Amount Collected</th></tr></thead>
              <tbody>
                ${d.daily_collection_report.slice(0, 12).map((r) => `
                  <tr><td>${esc(r.collection_date)}</td><td>${r.transactions}</td><td><strong>${formatINR(r.total_amount)}</strong></td></tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  } catch (err) {
    el.innerHTML = `<div class="alert-banner alert-error">${esc(err.message)}</div>`;
  }
}

/* ==================== TAB 7: DPDP PRIVACY & AUDIT ==================== */

async function loadPrivacyTab() {
  const el = document.getElementById("tab-content");
  el.innerHTML = `<div class="card">Loading DPDP Act consent records...</div>`;
  try {
    const data = await api(`/api/privacy/consents?page=${state.privacyPage}&page_size=15`);
    const s = data.summary;
    const canEdit = ["super_admin", "accounts_officer"].includes(state.user.role);

    el.innerHTML = `
      <div class="alert-banner alert-warn">
        <strong>DPDP Act Privacy Notice:</strong> ${esc(data.disclaimer)}
      </div>
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Total Consent Records</div><div class="kpi-value">${s.total_records.toLocaleString("en-IN")}</div></div>
        <div class="kpi-card green"><div class="kpi-label">Consents Granted</div><div class="kpi-value">${s.granted_count.toLocaleString("en-IN")}</div></div>
        <div class="kpi-card amber"><div class="kpi-label">Pending / Withdrawn</div><div class="kpi-value">${s.pending_or_withdrawn_count.toLocaleString("en-IN")}</div></div>
      </div>
      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h2 class="card-title">Guardian Consent Registry</h2></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Student</th><th>Guardian</th><th>Purpose</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>
                ${data.items.map((c) => `
                  <tr>
                    <td>${esc(c.student_name)}<br/><small>${esc(c.student_code)}</small></td>
                    <td>${esc(c.guardian_name)}</td>
                    <td><small>${esc(c.purpose)}</small></td>
                    <td>${c.consent_granted ? statusBadge("PAID") : statusBadge("OVERDUE")}</td>
                    <td>
                      ${canEdit ? `<button class="btn btn-outline btn-sm" onclick="toggleConsent(${c.id}, ${!c.consent_granted}, '${esc(c.guardian_name)}')">${c.consent_granted ? "Withdraw" : "Grant"}</button>` : "-"}
                    </td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
          <div class="pagination">
            <span>Page ${data.page} of ${data.total_pages}</span>
            <div style="display:flex;gap:6px;">
              <button class="btn btn-outline btn-sm" ${data.page<=1?"disabled":""} onclick="state.privacyPage--;loadPrivacyTab()">Prev</button>
              <button class="btn btn-outline btn-sm" ${data.page>=data.total_pages?"disabled":""} onclick="state.privacyPage++;loadPrivacyTab()">Next</button>
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h2 class="card-title">Security &amp; Admin Audit Log</h2></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Actor</th><th>Action</th><th>Entity</th><th>Time</th></tr></thead>
              <tbody>
                ${data.audit_logs.map((a) => `
                  <tr>
                    <td><strong>${esc(a.actor_username)}</strong></td>
                    <td>${esc(a.action)}<br/><small style="color:var(--slate-500);">${esc(a.details || "")}</small></td>
                    <td><code>${esc(a.entity_id || a.entity_type)}</code></td>
                    <td><small>${esc(a.created_at)}</small></td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  } catch (err) {
    el.innerHTML = `<div class="alert-banner alert-error">${esc(err.message)}</div>`;
  }
}

async function toggleConsent(consentId, newVal, guardianName) {
  try {
    await api(`/api/privacy/consents/${consentId}`, {
      method: "PUT",
      body: { consent_granted: newVal, granted_by_name: guardianName, notes: "Updated via DPDP Governance Console" },
    });
    toast("Consent status updated.", "success");
    loadPrivacyTab();
  } catch (err) {
    toast(err.message, "error");
  }
}

/* ==================== PARENT SELF-SERVICE PORTAL ==================== */

document.getElementById("parent-lookup-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const out = document.getElementById("parent-account-content");
  out.classList.remove("hidden");
  out.innerHTML = `<div class="card">Verifying student record...</div>`;

  try {
    const data = await api("/api/parent/lookup", {
      method: "POST",
      body: {
        student_code: document.getElementById("p-student-code").value.trim(),
        phone_last4: document.getElementById("p-phone-last4").value.trim(),
      },
    });
    const s = data.student;

    out.innerHTML = `
      <div class="card" style="margin-bottom:16px;">
        <div class="card-header">
          <div>
            <h2 class="card-title">${esc(s.full_name)} (${esc(s.student_code)})</h2>
            <div style="font-size:12.5px;color:var(--slate-500);">
              Class ${esc(s.class_name)}-${esc(s.section)} (Roll #${s.roll_number}) | Guardian: ${esc(s.guardian_name)} (${esc(s.masked_phone)})
            </div>
          </div>
          <span class="badge badge-info">Alert Channel: ${esc(s.preferred_channel)}</span>
        </div>

        <h3 style="margin:8px 0;font-size:14px;">Fee Dues &amp; Online UPI Payment</h3>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Term</th><th>Total</th><th>Paid</th><th>Pending</th><th>Due Date</th><th>Status</th><th>Action</th></tr></thead>
            <tbody>
              ${data.fee_dues.map((f) => `
                <tr>
                  <td><strong>${esc(f.term_name)}</strong> (${esc(f.academic_year)})</td>
                  <td>${formatINR(f.net_payable)}</td>
                  <td>${formatINR(f.amount_paid)}</td>
                  <td><strong>${formatINR(f.pending_amount)}</strong></td>
                  <td>${esc(f.due_date)}</td>
                  <td>${statusBadge(f.status)}</td>
                  <td>
                    ${f.pending_amount > 0
                      ? `<button class="btn btn-success btn-sm" onclick="openUpiDemoModal(${f.fee_assignment_id}, ${f.pending_amount}, '${esc(s.full_name)}', '${esc(s.student_code)}', true)">Pay via UPI Demo</button>`
                      : `<span style="color:var(--emerald-600);font-weight:700;">Paid</span>`}
                  </td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="grid-even-2">
        <div class="card">
          <div class="card-header"><h2 class="card-title">Digital Receipts</h2></div>
          ${data.receipts.length ? data.receipts.map((r) => `
            <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--slate-100);">
              <div>
                <strong>${esc(r.receipt_number)}</strong> (${esc(r.term_name)})<br/>
                <small style="color:var(--slate-500);">${formatINRExact(r.amount_paid)} • ${esc(r.payment_method)} • ${esc(r.issued_at)}</small>
              </div>
              <a href="/api/receipts/${esc(r.receipt_number)}/pdf" target="_blank" class="btn btn-outline btn-sm">PDF</a>
            </div>
          `).join("") : "<p>No receipts issued yet.</p>"}
        </div>

        <div class="card">
          <div class="card-header"><h2 class="card-title">School Notices &amp; SMS Feed</h2></div>
          ${data.notices.length ? data.notices.map((n) => `
            <div style="padding:8px 0;border-bottom:1px solid var(--slate-100);">
              <div style="display:flex;justify-content:space-between;">
                <strong>${esc(n.title)}</strong>
                <span class="badge badge-info">${esc(n.category)}</span>
              </div>
              <p style="margin:4px 0;font-size:12.5px;color:var(--slate-700);">${esc(n.message_body)}</p>
              <div class="sms-preview-box" style="font-size:11px;padding:6px 8px;">SMS: ${esc(n.sms_body)}</div>
            </div>
          `).join("") : "<p>No notices received.</p>"}
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h2 class="card-title">DPDP Act Parental Consent Preferences</h2></div>
        ${data.consents.map((c) => `
          <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--slate-100);">
            <div><strong>${esc(c.purpose)}</strong> <small>(${esc(c.consent_version)})</small></div>
            <div style="display:flex;align-items:center;gap:8px;">
              ${c.consent_granted ? statusBadge("PAID") : statusBadge("OVERDUE")}
              <button class="btn btn-outline btn-sm" onclick="parentToggleConsent(${c.id}, ${!c.consent_granted}, '${esc(s.guardian_name)}')">${c.consent_granted ? "Withdraw" : "Grant"}</button>
            </div>
          </div>
        `).join("")}
      </div>
    `;
  } catch (err) {
    out.innerHTML = `<div class="alert-banner alert-error">${esc(err.message)}</div>`;
  }
});

async function parentToggleConsent(consentId, granted, guardianName) {
  try {
    await api(`/api/parent/consent/${consentId}`, {
      method: "PUT",
      body: { consent_granted: granted, granted_by_name: guardianName },
    });
    toast("Parental consent preference updated.", "success");
    document.getElementById("parent-lookup-form").dispatchEvent(new Event("submit"));
  } catch (err) {
    toast(err.message, "error");
  }
}

/* ==================== BOOTSTRAP SESSION CHECK ==================== */

(async function init() {
  try {
    const data = await api("/api/auth/me");
    state.user = data.user;
    showAdminShell();
  } catch (_) {
    showLoginView();
  }
})();
