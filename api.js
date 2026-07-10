// =============================================
//  LexAI — Shared API Client
// =============================================

const API_BASE = "http://localhost:8000/api";

// ── Language helpers ───────────────────────
const LANGUAGES = [
  { code: "english",  label: "EN",  name: "English",  native: "English" },
  { code: "hindi",    label: "हि",  name: "Hindi",    native: "हिंदी"   },
  { code: "marathi",  label: "म",   name: "Marathi",  native: "मराठी"   },
  { code: "tamil",    label: "த",   name: "Tamil",    native: "தமிழ்"   },
  { code: "bengali",  label: "বা",  name: "Bengali",  native: "বাংলা"   },
  { code: "telugu",   label: "తె",  name: "Telugu",   native: "తెలుగు"  },
  { code: "gujarati", label: "ગુ",  name: "Gujarati", native: "ગુજરાતી" },
];
function getLang() { return localStorage.getItem("lexai_lang") || "english"; }
function setLang(lang) {
  localStorage.setItem("lexai_lang", lang);
  _updateLangSelector();
  _updateTopbarLang();
  const l = LANGUAGES.find(x => x.code === lang);
  if (l) showToast(`Language: ${l.native} — new analyses & chats will be in ${l.name}`, "success");
}
function _updateTopbarLang() {
  const el = document.getElementById("topbar-lang-badge");
  if (!el) return;
  const cur = getLang();
  const l = LANGUAGES.find(x => x.code === cur);
  if (!l || cur === "english") { el.style.display = "none"; return; }
  el.style.display = "inline-flex";
  el.textContent = "🌐 " + l.native;
}
function injectTopbarLang() {
  const topbar = document.querySelector(".topbar");
  if (!topbar || document.getElementById("topbar-lang-badge")) return;
  const badge = document.createElement("span");
  badge.id = "topbar-lang-badge";
  badge.style.cssText = "display:none;align-items:center;background:rgba(26,86,255,0.15);border:1px solid rgba(26,86,255,0.3);color:#6fa3ff;padding:4px 12px;border-radius:100px;font-size:0.75rem;font-weight:700;margin-right:8px";
  // Insert before first child of topbar's button area
  const btnArea = topbar.querySelector("div:last-child") || topbar;
  btnArea.prepend(badge);
  _updateTopbarLang();
}
function _updateLangSelector() {
  const cur = getLang();
  document.querySelectorAll(".lang-btn").forEach(btn => {
    btn.classList.toggle("lang-active", btn.dataset.lang === cur);
  });
}
function injectLangSelector() {
  if (document.getElementById("lang-selector")) return;
  const nav = document.querySelector(".sidebar-nav");
  if (!nav) return;
  const cur = getLang();
  const div = document.createElement("div");
  div.id = "lang-selector";
  div.innerHTML = `
    <div class="lang-selector-label">🌐 Language</div>
    <div class="lang-btns">
      ${LANGUAGES.map(l => `
        <button class="lang-btn${l.code === cur ? " lang-active" : ""}"
          data-lang="${l.code}" title="${l.name} — ${l.native}"
          onclick="setLang('${l.code}')">${l.label}</button>
      `).join("")}
    </div>`;
  nav.after(div);
}
document.addEventListener("DOMContentLoaded", () => {
  injectLangSelector();
  injectTopbarLang();
});

async function apiCall(endpoint, options = {}) {
  const token = localStorage.getItem("lexai_token");
  const isFormData = options.body instanceof FormData;
  const headers = {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    "X-Language": getLang(),
    ...(options.headers || {}),
  };

  let res;
  try {
    res = await fetch(`${API_BASE}${endpoint}`, { ...options, headers });
  } catch (e) {
    throw new Error("Cannot connect to server. Make sure the backend is running on port 8000.");
  }

  if (res.status === 401) {
    localStorage.removeItem("lexai_token");
    localStorage.removeItem("lexai_user");
    if (!window.location.pathname.includes("login")) {
      window.location.href = "/login.html";
    }
    return;
  }

  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/pdf")) {
    return res.blob();
  }

  let data;
  try {
    data = await res.json();
  } catch {
    throw new Error("Invalid server response");
  }

  if (!res.ok) {
    throw new Error(data.detail || "Something went wrong");
  }
  return data;
}

// Auth helpers
function getUser() {
  try { return JSON.parse(localStorage.getItem("lexai_user")); } catch { return null; }
}
function getToken() { return localStorage.getItem("lexai_token"); }
function isLoggedIn() { return !!getToken(); }
function logout() {
  localStorage.removeItem("lexai_token");
  localStorage.removeItem("lexai_user");
  window.location.href = "/login.html";
}
function requireAuth() {
  if (!isLoggedIn()) window.location.href = "/login.html";
}

// Toast notification
function showToast(msg, type = "info") {
  const existing = document.getElementById("lexai-toast");
  if (existing) existing.remove();
  const t = document.createElement("div");
  t.id = "lexai-toast";
  t.className = `toast toast-${type}`;
  t.textContent = msg;
  document.body.appendChild(t);
  setTimeout(() => t.classList.add("toast-show"), 10);
  setTimeout(() => { t.classList.remove("toast-show"); setTimeout(() => t.remove(), 300); }, 3500);
}

// Format date
function fmtDate(iso) {
  return new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}
function fmtDateTime(iso) {
  return new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

// Risk color helper
function riskColor(level) {
  return { HIGH: "#ff4d4d", MEDIUM: "#ffaa00", LOW: "#22c55e" }[level] || "#8892b0";
}
function riskBg(level) {
  return { HIGH: "rgba(255,77,77,0.12)", MEDIUM: "rgba(255,170,0,0.12)", LOW: "rgba(34,197,94,0.12)" }[level] || "rgba(255,255,255,0.06)";
}
function riskBorder(level) {
  return { HIGH: "rgba(255,77,77,0.3)", MEDIUM: "rgba(255,170,0,0.3)", LOW: "rgba(34,197,94,0.3)" }[level] || "rgba(255,255,255,0.1)";
}
