import { ApiClient } from "./api.js";
import { I18N } from "./i18n.js";

const api = new ApiClient();
let currentLang = "uz";
let soundEnabled = true;
let autoSceneTimer = null;
let selectedEventId = null;

// Interactive Radar & Zone Editor state
let greenPoly = [[100, 100], [230, 100], [230, 220], [100, 220]];
let redPoly = [[370, 100], [520, 100], [520, 240], [370, 240]];
let drawingMode = null;
let trackPos = { x: 160, y: 160, dx: 2.2 };

export function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.style.display = "block";
  setTimeout(() => { el.style.display = "none"; }, 3000);
}
window.showToast = showToast;

function playBeep() {
  if (!soundEnabled) return;
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator();
    osc.frequency.value = 660;
    osc.connect(ctx.destination);
    osc.start();
    setTimeout(() => { osc.stop(); ctx.close(); }, 120);
  } catch {
    // ignore audio block
  }
}

function applyI18n(lang) {
  currentLang = lang;
  const dict = I18N[lang] || I18N.uz;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (dict[key]) el.textContent = dict[key];
  });
}

function switchTab(tabName) {
  document.querySelectorAll(".tab-view").forEach((s) => s.classList.add("hidden"));
  const target = document.getElementById(`tab-${tabName}`);
  if (target) target.classList.remove("hidden");
  document.querySelectorAll(".nav-tab").forEach((b) => {
    b.classList.toggle("active", b.getAttribute("data-tab") === tabName);
  });
}

document.querySelectorAll(".nav-tab").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.getAttribute("data-tab")));
});

document.getElementById("lang-select").addEventListener("change", (e) => applyI18n(e.target.value));
document.getElementById("theme-toggle").addEventListener("click", () => {
  const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
});
document.getElementById("presenter-btn").addEventListener("click", () => {
  switchTab("sim");
  showToast("Investor / Presenter rejimi ochildi");
});

// ROI Calculator + 12-month SVG chart
function updateROI() {
  const loss = Number(document.getElementById("roi-loss").value || 0);
  const rec = Number(document.getElementById("roi-recovery").value || 0) / 100;
  const regs = Number(document.getElementById("roi-regs").value || 1);
  const planPrice = Number(document.getElementById("roi-plan").value || 390000);
  const cost = planPrice === 290000 ? planPrice * regs : planPrice;
  const monthlySaved = loss * rec - cost;
  const paybackDays = monthlySaved > 0 ? Math.max(1, Math.round(cost / (monthlySaved / 30))) : 0;
  const roiMult = cost > 0 ? ((loss * rec) / cost).toFixed(1) : "0";

  document.getElementById("roi-output").innerHTML = `
    <strong>Taxminiy oylik sof tejash:</strong> ${Math.round(monthlySaved).toLocaleString()} UZS<br/>
    <strong>Taxminiy qoplanish muddati:</strong> ${paybackDays} kun | <strong>ROI:</strong> ~${roiMult}x
  `;

  const svg = document.getElementById("roi-chart");
  const bars = [];
  const maxVal = Math.max(1, monthlySaved * 12);
  for (let m = 1; m <= 12; m++) {
    const val = Math.max(0, monthlySaved * m);
    const h = Math.round((val / maxVal) * 160);
    const x = 18 + (m - 1) * 38;
    bars.push(`<rect x="${x}" y="${185 - h}" width="26" height="${h}" rx="4" fill="#1D4ED8"/>`);
    bars.push(`<text x="${x + 13}" y="205" font-size="10" fill="#64748B" text-anchor="middle">${m}</text>`);
  }
  svg.innerHTML = bars.join("");
}
document.getElementById("roi-calc-btn").addEventListener("click", updateROI);
updateROI();

// Radar & Polygon Editor
const canvas = document.getElementById("radar-canvas");
const ctx = canvas.getContext("2d");

function drawPoly(poly, stroke, fill) {
  if (poly.length < 2) return;
  ctx.beginPath();
  ctx.moveTo(poly[0][0], poly[0][1]);
  for (let i = 1; i < poly.length; i++) ctx.lineTo(poly[i][0], poly[i][1]);
  ctx.closePath();
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.strokeStyle = stroke;
  ctx.lineWidth = 2;
  ctx.stroke();
}

function renderRadar() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  drawPoly(greenPoly, "#22C55E", "rgba(34,197,94,0.18)");
  drawPoly(redPoly, "#EF4444", "rgba(239,68,68,0.18)");

  trackPos.x += trackPos.dx;
  if (trackPos.x > 540 || trackPos.x < 90) trackPos.dx *= -1;
  ctx.beginPath();
  ctx.arc(trackPos.x, trackPos.y, 8, 0, Math.PI * 2);
  ctx.fillStyle = "#3B82F6";
  ctx.fill();
  requestAnimationFrame(renderRadar);
}
requestAnimationFrame(renderRadar);

document.getElementById("draw-green-btn").addEventListener("click", () => {
  drawingMode = "green";
  greenPoly = [];
  showToast("Yashil zona uchun 3+ nuqta bosing");
});
document.getElementById("draw-red-btn").addEventListener("click", () => {
  drawingMode = "red";
  redPoly = [];
  showToast("Qizil zona uchun 3+ nuqta bosing");
});
document.getElementById("reset-zones-btn").addEventListener("click", () => {
  drawingMode = null;
  greenPoly = [[100, 100], [230, 100], [230, 220], [100, 220]];
  redPoly = [[370, 100], [520, 100], [520, 240], [370, 240]];
});
canvas.addEventListener("click", (e) => {
  if (!drawingMode) return;
  const rect = canvas.getBoundingClientRect();
  const x = Math.round(((e.clientX - rect.left) / rect.width) * canvas.width);
  const y = Math.round(((e.clientY - rect.top) / rect.height) * canvas.height);
  if (drawingMode === "green") greenPoly.push([x, y]);
  else redPoly.push([x, y]);
});

// Heatmap
const hm = document.getElementById("heatmap-grid");
for (let h = 8; h <= 23; h++) {
  const load = (h >= 17 && h <= 20) ? 6 : (h >= 12 && h <= 14 ? 4 : 2);
  const bg = load >= 5 ? "var(--zone-red-bg)" : load >= 4 ? "var(--warn-amber-bg)" : "var(--zone-green-bg)";
  hm.innerHTML += `<div class="heatmap-cell" style="background:${bg}">${h}:00<br/>${load} kishi</div>`;
}

// Refresh Dashboard & Journal
async function refreshData() {
  const health = await api.checkBackend();
  document.getElementById("mode-badge").textContent = api.mode;
  document.getElementById("accuracy-badge").textContent =
    health.accuracy_status === "o'lchangan" ? "Aniqlik: o'lchangan" : I18N[currentLang].accuracy_unmeasured;

  const events = await api.getEvents();
  const ratings = await api.getShiftRatings();

  document.getElementById("kpi-events").textContent = String(events.length);
  const kx = document.getElementById("kun-xulosasi-text");
  if (kx) kx.textContent = "Bugun " + events.length + " ta signal qayd etildi (" + api.mode + ").";
  document.getElementById("kpi-loss").textContent = `${(events.length * 45000).toLocaleString()} UZS`;
  document.getElementById("kpi-rating").textContent = ratings[0] ? `${ratings[0].score}/100 (${ratings[0].grade})` : "-";

  document.getElementById("shifts-list").innerHTML = ratings
    .map((r) => `<div><strong>${r.register_id}</strong>: ${r.score}/100 (${r.grade})</div>`)
    .join("");

  const q = document.getElementById("journal-search").value.toLowerCase();
  const fType = document.getElementById("journal-filter").value;
  const filtered = events.filter((ev) =>
    (!fType || ev.type === fType) &&
    (!q || ev.register_id.toLowerCase().includes(q) || ev.event_id.toLowerCase().includes(q))
  );

  document.getElementById("journal-tbody").innerHTML = filtered
    .map((ev) => `
      <tr>
        <td>${ev.ts_end}</td>
        <td>${ev.register_id}</td>
        <td>${ev.cashier_id || "Kassir (SINTETIK)"}</td>
        <td><span class="badge ${ev.type === "bypass_scan" || ev.type === "pos_mismatch" ? "red" : "warn"}">${ev.type}</span></td>
        <td>${Math.round((ev.confidence || 0.85) * 100)}%</td>
        <td>${ev.verdict || ev.review_status || "yangi"}</td>
        <td><button onclick="window.openEventModal('${ev.event_id}')">Ko'rish</button></td>
      </tr>
    `)
    .join("");
}

window.openEventModal = async (eventId) => {
  selectedEventId = eventId;
  const events = await api.getEvents();
  const ev = events.find((e) => e.event_id === eventId);
  if (!ev) return;
  document.getElementById("modal-body").innerHTML = `
    <p><strong>ID:</strong> ${ev.event_id}</p>
    <p><strong>Kassa:</strong> ${ev.register_id} | <strong>Vaqt:</strong> ${ev.ts_end}</p>
    <p><strong>Turi:</strong> ${ev.type} | <strong>Ishonch:</strong> ${Math.round((ev.confidence || 0.85) * 100)}%</p>
    <p class="muted"><strong>Eslatma:</strong> ${I18N[currentLang].cashier_warning}</p>
  `;
  document.getElementById("event-modal").style.display = "flex";
};

document.getElementById("close-modal-btn").addEventListener("click", () => {
  document.getElementById("event-modal").style.display = "none";
});
document.getElementById("modal-confirm-btn").addEventListener("click", () => {
  if (selectedEventId) api.reviewEventLocalOrRemote(selectedEventId, "tasdiqlandi", "");
  document.getElementById("event-modal").style.display = "none";
  showToast("Tasdiqlandi");
  

});

// Billing monthly/annual (2 months free) toggle
const btnM = document.getElementById("bill-monthly-btn");
const btnA = document.getElementById("bill-annual-btn");
if (btnM && btnA) {
  btnM.addEventListener("click", () => {
    btnM.classList.add("primary");
    btnA.classList.remove("primary");
    document.getElementById("price-starter").textContent = "390 000 UZS / oy";
    document.getElementById("price-pro").textContent = "990 000 UZS / oy";
    document.getElementById("price-chain").textContent = "290 000 UZS / kassa";
  });
  btnA.addEventListener("click", () => {
    btnA.classList.add("primary");
    btnM.classList.remove("primary");
    document.getElementById("price-starter").textContent = "3 900 000 UZS / yil (2 oy bepul)";
    document.getElementById("price-pro").textContent = "9 900 000 UZS / yil (2 oy bepul)";
    document.getElementById("price-chain").textContent = "2 900 000 UZS / kassa / yil";
  });
}

// POS Audit form
const posForm = document.getElementById("pos-audit-form");
if (posForm) {
  posForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const payload = {
      receipt_id: fd.get("receipt_id"),
      store_id: "store-chilonzor-01",
      register_id: fd.get("register_id"),
      ts: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"),
      items_count: 2,
      total_uzs: Number(fd.get("total_uzs"))
    };
    try {
      const res = await fetch("/api/v1/pos/receipts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      if (res.ok) {
        const d = await res.json();
        document.getElementById("pos-audit-msg").textContent = `Chek ${d.receipt_id}: ${d.audit_status || d.status}`;
        showToast("POS chek qabul qilindi");
        e.target.reset();
        return;
      }
    } catch {
      // demo fallback
    }
    document.getElementById("pos-audit-msg").textContent = `DEMO: Chek ${payload.receipt_id} saqlandi`;
    showToast("POS chek (DEMO) qabul qilindi");
    e.target.reset();
  });
}


const promoBtn = document.getElementById("promo-apply-btn");
if (promoBtn) {
  promoBtn.addEventListener("click", async () => {
    const code = (document.getElementById("promo-code-input").value || "").trim();
    if (!code) { showToast("Promo-kod kiriting"); return; }
    try {
      const headers = { "Content-Type": "application/json" };
      if (api.token) headers["Authorization"] = "Bearer " + api.token;
      const res = await fetch("/api/v2/billing/promo/apply", {
        method: "POST",
        headers,
        body: JSON.stringify({ code, registers_count: 3 })
      });
      const d = await res.json();
      if (res.ok) {
        document.getElementById("promo-status-msg").textContent = "Faollashdi: " + d.display_badge;
        showToast("Promo-kod qo'llandi!");
      } else {
        document.getElementById("promo-status-msg").textContent = (d.error && d.error.message) || d.detail || "Xato";
      }
    } catch {
      document.getElementById("promo-status-msg").textContent = "Backend bilan aloqa yo'q";
    }
  });
}


const demoLoginBtn = document.getElementById("demo-login-btn");
if (demoLoginBtn) {
  demoLoginBtn.addEventListener("click", async () => {
    const role = document.getElementById("demo-role-select").value;
    try {
      const res = await fetch(`/api/v2/auth/demo-login?role=${encodeURIComponent(role)}`, { method: "POST" });
      if (res.ok) {
        const d = await res.json();
        api.token = d.access_token;
        api.mode = "DEMO";
        document.getElementById("mode-badge").textContent = "DEMO (" + role + ")";
        showToast("Demo kirish: " + role);
        await refreshData();
        return;
      }
    } catch {
      // offline demo fallback
    }
    document.getElementById("mode-badge").textContent = "DEMO (" + role + ")";
    showToast("Demo kirish (lokal): " + role);
  });
}

const demoResetBtn = document.getElementById("demo-reset-btn");
if (demoResetBtn) {
  demoResetBtn.addEventListener("click", async () => {
    try {
      await fetch("/api/v2/demo/reset", { method: "POST" });
    } catch {
      // ignore offline
    }
    showToast("Demo ma'lumotlar qayta tiklandi (SINTETIK)");
    await refreshData();
  });
}

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/static/sw.js").catch(() => null);
}


// A11y Large Font & Cmd+K Command Palette
const a11yBtn = document.getElementById("a11y-font-btn");
if (a11yBtn) {
  a11yBtn.addEventListener("click", () => {
    const big = document.body.style.fontSize === "17px";
    document.body.style.fontSize = big ? "" : "17px";
    showToast(big ? "Oddiy shrift" : "Katta shrift yoqildi");
  });
}
const cmdkModal = document.getElementById("cmdk-modal");
const cmdkOpen = document.getElementById("cmdk-open-btn");
const cmdkClose = document.getElementById("cmdk-close-btn");
if (cmdkOpen && cmdkModal) {
  cmdkOpen.addEventListener("click", () => { cmdkModal.style.display = "flex"; });
}
if (cmdkClose && cmdkModal) {
  cmdkClose.addEventListener("click", () => { cmdkModal.style.display = "none"; });
}
window.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k" && cmdkModal) {
    e.preventDefault();
    cmdkModal.style.display = cmdkModal.style.display === "flex" ? "none" : "flex";
  }
});

refreshData();
