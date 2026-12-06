(function () {
  const path = window.location.pathname;
  const params = new URLSearchParams(window.location.search);
  const viewEl = document.getElementById("auth-view");
  const alertEl = document.getElementById("auth-alert");
  const wakeEl = document.getElementById("wakeup-banner");
  const langSel = document.getElementById("auth-lang");
  const themeBtn = document.getElementById("auth-theme-btn");

  let lang = localStorage.getItem("kn_lang") || "uz";
  let theme = localStorage.getItem("kn_theme") || "light";
  document.documentElement.setAttribute("data-theme", theme);
  langSel.value = lang;

  const T = {
    uz: {
      login_title: "Tizimga kirish",
      reg_title: "Ro'yxatdan o'tish (30 kun sinov)",
      forgot_title: "Parolni tiklash",
      reset_title: "Yangi parol o'rnatish",
      verify_title: "Hisobni tasdiqlash",
      invite_title: "Jamoa taklifini qabul qilish",
      account_title: "Hisob va Xavfsizlik",
      email_or_phone: "Email yoki telefon (+998...)",
      password: "Parol (kamida 10 belgi)",
      show: "Ko'rsatish",
      hide: "Yashirish",
      remember: "Meni eslab qol (30 kun)",
      submit_login: "Kirish",
      submit_reg: "Ro'yxatdan o'tish",
      demo_title: "Demo kirish (faqat DEMO rejimda)",
      offline: "Internet aloqasi yo'q (oflayn). Qayta urinib ko'ring.",
    },
    ru: {
      login_title: "Вход в систему",
      reg_title: "Регистрация (30 дней тест)",
      forgot_title: "Восстановление пароля",
      reset_title: "Новый пароль",
      verify_title: "Подтверждение аккаунта",
      invite_title: "Принять приглашение",
      account_title: "Аккаунт и безопасность",
      email_or_phone: "Email или телефон (+998...)",
      password: "Пароль (минимум 10 символов)",
      show: "Показать",
      hide: "Скрыть",
      remember: "Запомнить меня (30 дней)",
      submit_login: "Войти",
      submit_reg: "Зарегистрироваться",
      demo_title: "Демо-вход (только в DEMO режиме)",
      offline: "Нет подключения к интернету (офлайн).",
    },
    en: {
      login_title: "Sign In",
      reg_title: "Create Account (30-day trial)",
      forgot_title: "Reset Password",
      reset_title: "Set New Password",
      verify_title: "Verify Account",
      invite_title: "Accept Team Invite",
      account_title: "Account & Security",
      email_or_phone: "Email or phone (+998...)",
      password: "Password (min 10 chars)",
      show: "Show",
      hide: "Hide",
      remember: "Remember me (30 days)",
      submit_login: "Sign In",
      submit_reg: "Create Account",
      demo_title: "Demo Login (DEMO mode only)",
      offline: "You appear to be offline.",
    },
  };
  const tr = (k) => (T[lang] && T[lang][k]) || T.uz[k] || k;

  langSel.addEventListener("change", () => {
    lang = langSel.value;
    localStorage.setItem("kn_lang", lang);
    render();
  });
  themeBtn.addEventListener("click", () => {
    theme = theme === "light" ? "dark" : "light";
    localStorage.setItem("kn_theme", theme);
    document.documentElement.setAttribute("data-theme", theme);
  });

  function showAlert(msg, ok) {
    alertEl.textContent = msg;
    alertEl.className = "alert-box " + (ok ? "alert-ok" : "alert-err");
    alertEl.style.display = "block";
  }

  async function apiCall(url, opts = {}) {
    if (!navigator.onLine) {
      throw new Error(tr("offline"));
    }
    const timer = setTimeout(() => { wakeEl.style.display = "block"; }, 2500);
    try {
      const headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
      const tok = localStorage.getItem("kn_access_token");
      if (tok) headers.Authorization = `Bearer ${tok}`;
      const res = await fetch(url, Object.assign({}, opts, { headers, credentials: "include" }));
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const msg = (data.error && data.error.message) || data.detail || "Xatolik yuz berdi";
        throw new Error(msg);
      }
      return data;
    } finally {
      clearTimeout(timer);
      wakeEl.style.display = "none";
    }
  }

  function wirePasswordToggles() {
    document.querySelectorAll(".pw-toggle").forEach((btn) => {
      btn.addEventListener("click", () => {
        const inp = document.getElementById(btn.getAttribute("data-target"));
        if (!inp) return;
        const isPw = inp.type === "password";
        inp.type = isPw ? "text" : "password";
        btn.textContent = isPw ? tr("hide") : tr("show");
      });
    });
    const pwInp = document.getElementById("pw-strength-input");
    const fill = document.getElementById("pw-strength-fill");
    if (pwInp && fill) {
      pwInp.addEventListener("input", () => {
        const v = pwInp.value;
        let sc = 0;
        if (v.length >= 10) sc += 25;
        if (/[A-Z]/.test(v) && /[a-z]/.test(v)) sc += 25;
        if (/\d/.test(v)) sc += 25;
        if (/[^A-Za-z0-9]/.test(v) || v.length >= 14) sc += 25;
        fill.style.width = sc + "%";
        fill.style.background = sc < 50 ? "#DC2626" : sc < 75 ? "#D97706" : "#16A34A";
      });
    }
  }

  async function render() {
    const token = localStorage.getItem("kn_access_token");
    if (path === "/login" && token) {
      window.location.href = params.get("next") || "/";
      return;
    }
    if (path === "/account" && !token) {
      window.location.href = "/login?next=" + encodeURIComponent("/account");
      return;
    }

    let pub = { app_mode: "demo", email_enabled: false, telegram_bot_username: "KassaNazoratBot" };
    try { pub = await apiCall("/api/v2/auth/config-public"); } catch (_) {}

    if (path === "/register") {
      viewEl.innerHTML = `
        <h2 style="margin-top:0">${tr("reg_title")}</h2>
        <form id="reg-form">
          <div class="auth-field"><label for="reg-name">Ism familiya</label><input id="reg-name" name="name" autocomplete="name" required /></div>
          <div class="auth-field"><label for="reg-email">Email (ixtiyoriy, agar telefon bo'lsa)</label><input id="reg-email" type="email" inputmode="email" autocomplete="email" /></div>
          <div class="auth-field"><label for="reg-phone">Telefon (+998... Telegram tasdiqlash uchun)</label><input id="reg-phone" type="tel" inputmode="tel" autocomplete="tel" placeholder="+998901234567" /></div>
          <div class="auth-field"><label for="reg-org">Do'kon / tashkilot nomi</label><input id="reg-org" required /></div>
          <div class="auth-field"><label for="reg-type">Do'kon turi</label>
            <select id="reg-type"><option value="minimarket">Minimarket</option><option value="dokon">Do'kon</option><option value="dorixona">Dorixona</option><option value="boshqa">Boshqa</option></select>
          </div>
          <div class="auth-field"><label for="pw-strength-input">${tr("password")}</label>
            <div class="pw-wrap"><input id="pw-strength-input" type="password" autocomplete="new-password" minlength="10" required />
            <button type="button" class="pw-toggle" data-target="pw-strength-input">${tr("show")}</button></div>
            <div class="strength-bar"><div id="pw-strength-fill" class="strength-fill"></div></div>
          </div>
          <div class="auth-field"><label for="reg-promo">Promo-kod (ixtiyoriy)</label><input id="reg-promo" /></div>
          <div class="auth-field"><label for="reg-ref">Referal kodi (ixtiyoriy)</label><input id="reg-ref" /></div>
          <div class="auth-field"><label style="display:flex;gap:8px;align-items:center;font-weight:400"><input type="checkbox" id="reg-terms" style="width:auto" required /> Foydalanish shartlari va maxfiylik siyosatiga roziman</label></div>
          <button type="submit" class="btn-primary-lg">${tr("submit_reg")}</button>
        </form>
        <div class="nav-links"><a href="/login">Hisobingiz bormi? Kirish</a><a href="/verify-email">Telegram kod bilan tasdiqlash</a></div>`;
      wirePasswordToggles();
      document.getElementById("reg-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          const res = await apiCall("/api/v2/auth/register", {
            method: "POST",
            body: JSON.stringify({
              full_name: document.getElementById("reg-name").value,
              email: document.getElementById("reg-email").value || null,
              phone: document.getElementById("reg-phone").value || null,
              organization_name: document.getElementById("reg-org").value,
              store_type: document.getElementById("reg-type").value,
              password: document.getElementById("pw-strength-input").value,
              promo_code: document.getElementById("reg-promo").value || null,
              referral_code: document.getElementById("reg-ref").value || null,
              terms_accepted: document.getElementById("reg-terms").checked,
            }),
          });
          showAlert(res.message + (res.dev_telegram_otp ? ` (DEV OTP: ${res.dev_telegram_otp})` : ""), true);
        } catch (err) { showAlert(err.message, false); }
      });
      return;
    }

    if (path === "/verify-email") {
      const urlTok = params.get("token");
      viewEl.innerHTML = `
        <h2 style="margin-top:0">${tr("verify_title")}</h2>
        <div id="verify-status"></div>
        <hr style="margin:18px 0;border:none;border-top:1px solid #E2E8F0"/>
        <form id="tg-otp-form">
          <p style="font-size:14px">Telegram (@${pub.telegram_bot_username}) ga <code>/start</code> bosing va 6 xonali kodni kiriting:</p>
          <div class="auth-field"><label for="v-ident">${tr("email_or_phone")}</label><input id="v-ident" required /></div>
          <div class="auth-field"><label for="v-code">Telegram 6 xonali kod</label><input id="v-code" inputmode="numeric" required /></div>
          <button type="submit" class="btn-primary-lg">Tasdiqlash</button>
        </form>
        <div class="nav-links"><a href="/login">Kirish sahifasi</a></div>`;
      if (urlTok) {
        try {
          const r = await apiCall("/api/v2/auth/verify-email", { method: "POST", body: JSON.stringify({ token: urlTok }) });
          showAlert(r.message, true);
        } catch (err) { showAlert(err.message, false); }
      }
      document.getElementById("tg-otp-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          const r = await apiCall("/api/v2/auth/telegram/verify-code", {
            method: "POST",
            body: JSON.stringify({ identifier: document.getElementById("v-ident").value, code: document.getElementById("v-code").value, purpose: "register" }),
          });
          showAlert(r.message, true);
        } catch (err) { showAlert(err.message, false); }
      });
      return;
    }

    if (path === "/forgot-password") {
      viewEl.innerHTML = `
        <h2 style="margin-top:0">${tr("forgot_title")}</h2>
        <form id="fp-form">
          <div class="auth-field"><label for="fp-ident">${tr("email_or_phone")}</label><input id="fp-ident" required /></div>
          <button type="submit" class="btn-primary-lg">Tiklash kodini yuborish</button>
        </form>
        <div class="nav-links"><a href="/reset-password">Kod/token bormi? Yangi parol</a><a href="/login">Kirish</a></div>`;
      document.getElementById("fp-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          const r = await apiCall("/api/v2/auth/forgot-password", { method: "POST", body: JSON.stringify({ identifier: document.getElementById("fp-ident").value }) });
          showAlert(r.message + (r.dev_telegram_otp ? ` (DEV OTP: ${r.dev_telegram_otp})` : ""), true);
        } catch (err) { showAlert(err.message, false); }
      });
      return;
    }

    if (path === "/reset-password") {
      const urlTok = params.get("token") || "";
      viewEl.innerHTML = `
        <h2 style="margin-top:0">${tr("reset_title")}</h2>
        <form id="rp-form">
          <div class="auth-field"><label for="rp-tok">Tiklash tokeni (yoki Telegram kod uchun email/tel)</label><input id="rp-tok" value="${urlTok}" required /></div>
          <div class="auth-field"><label for="rp-otp">Telegram kod (agar Telegram orqali bo'lsa)</label><input id="rp-otp" inputmode="numeric" /></div>
          <div class="auth-field"><label for="pw-strength-input">Yangi parol (kamida 10 belgi)</label>
            <div class="pw-wrap"><input id="pw-strength-input" type="password" autocomplete="new-password" minlength="10" required />
            <button type="button" class="pw-toggle" data-target="pw-strength-input">${tr("show")}</button></div>
            <div class="strength-bar"><div id="pw-strength-fill" class="strength-fill"></div></div>
          </div>
          <button type="submit" class="btn-primary-lg">Parolni yangilash</button>
        </form>`;
      wirePasswordToggles();
      document.getElementById("rp-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          const otp = document.getElementById("rp-otp").value.trim();
          if (otp) {
            const r = await apiCall("/api/v2/auth/telegram/verify-code", {
              method: "POST",
              body: JSON.stringify({ identifier: document.getElementById("rp-tok").value, code: otp, purpose: "reset_password", new_password: document.getElementById("pw-strength-input").value }),
            });
            showAlert(r.message, true);
          } else {
            const r = await apiCall("/api/v2/auth/reset-password", {
              method: "POST",
              body: JSON.stringify({ token: document.getElementById("rp-tok").value, new_password: document.getElementById("pw-strength-input").value }),
            });
            showAlert(r.message, true);
          }
        } catch (err) { showAlert(err.message, false); }
      });
      return;
    }

    if (path === "/accept-invite") {
      const urlTok = params.get("token") || "";
      viewEl.innerHTML = `
        <h2 style="margin-top:0">${tr("invite_title")}</h2>
        <form id="inv-form">
          <div class="auth-field"><label for="inv-tok">Taklif tokeni</label><input id="inv-tok" value="${urlTok}" required /></div>
          <div class="auth-field"><label for="inv-name">Ism familiya</label><input id="inv-name" autocomplete="name" required /></div>
          <div class="auth-field"><label for="pw-strength-input">${tr("password")}</label>
            <div class="pw-wrap"><input id="pw-strength-input" type="password" autocomplete="new-password" minlength="10" required />
            <button type="button" class="pw-toggle" data-target="pw-strength-input">${tr("show")}</button></div>
          </div>
          <button type="submit" class="btn-primary-lg">Jamoaga qo'shilish</button>
        </form>`;
      wirePasswordToggles();
      document.getElementById("inv-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          const r = await apiCall("/api/v2/team/accept-invite", {
            method: "POST",
            body: JSON.stringify({ token: document.getElementById("inv-tok").value, full_name: document.getElementById("inv-name").value, password: document.getElementById("pw-strength-input").value }),
          });
          showAlert(`Muvaffaqiyatli qo'shildingiz (Rol: ${r.role})`, true);
        } catch (err) { showAlert(err.message, false); }
      });
      return;
    }

    if (path === "/account") {
      const me = await apiCall("/api/v2/auth/me").catch(() => null);
      const sess = await apiCall("/api/v2/auth/sessions").catch(() => ({ items: [] }));
      viewEl.innerHTML = `
        <h2 style="margin-top:0">${tr("account_title")}</h2>
        <p><strong>${me ? me.full_name : ""}</strong> (${me ? me.role : ""}) — ${me ? me.email : ""}</p>
        <button type="button" id="btn-2fa-enable" class="btn-secondary-lg">2FA (TOTP) yoqish</button>
        <div id="twofa-box" style="margin-top:10px"></div>
        <h3 style="margin-top:18px">Faol sessiyalar (${sess.items.length})</h3>
        <div id="sess-list">${sess.items.map((s) => `<div style="display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid #E2E8F0;font-size:13px"><span>${s.ip_addr} (${s.user_agent.slice(0, 22)})</span><button data-sid="${s.id}" class="rev-ses">Chiqarish</button></div>`).join("")}</div>
        <button type="button" id="btn-logout" class="btn-secondary-lg">Chiqish (joriy qurilma)</button>
        <button type="button" id="btn-logout-all" class="btn-secondary-lg" style="color:#DC2626">Hamma qurilmadan chiqish</button>
        <div class="nav-links"><a href="/">Boshqaruv paneliga qaytish</a></div>`;

      document.querySelectorAll(".rev-ses").forEach((b) => {
        b.addEventListener("click", async () => {
          await apiCall(`/api/v2/auth/sessions/${b.getAttribute("data-sid")}`, { method: "DELETE" });
          render();
        });
      });
      document.getElementById("btn-2fa-enable").addEventListener("click", async () => {
        const r = await apiCall("/api/v2/auth/2fa/enable", { method: "POST" });
        document.getElementById("twofa-box").innerHTML = `<p style="font-size:13px">Secret: <code>${r.secret}</code><br/>URI: <code>${r.otpauth_uri}</code></p><input id="tfa-c" placeholder="6 xonali kod"/><button id="tfa-ok" class="btn-primary-lg">Tasdiqlash</button>`;
        document.getElementById("tfa-ok").addEventListener("click", async () => {
          try {
            const c = await apiCall("/api/v2/auth/2fa/confirm", { method: "POST", body: JSON.stringify({ code: document.getElementById("tfa-c").value }) });
            showAlert("2FA yoqildi! Zaxira kodlar: " + c.backup_codes.join(", "), true);
          } catch (err) { showAlert(err.message, false); }
        });
      });
      document.getElementById("btn-logout").addEventListener("click", async () => {
        await apiCall("/api/v2/auth/logout", { method: "POST" }).catch(() => {});
        localStorage.removeItem("kn_access_token");
        window.location.href = "/login";
      });
      document.getElementById("btn-logout-all").addEventListener("click", async () => {
        await apiCall("/api/v2/auth/logout-all", { method: "POST" }).catch(() => {});
        localStorage.removeItem("kn_access_token");
        window.location.href = "/login";
      });
      return;
    }

    // Default: /login
    const demoHtml = pub.app_mode === "demo"
      ? `<div style="margin-top:16px;padding:12px;border-radius:10px;background:#F1F5F9">
           <strong style="font-size:13px">${tr("demo_title")}</strong>
           <div style="display:flex;gap:8px;margin-top:8px">
             <select id="demo-role"><option value="owner">Owner</option><option value="manager">Manager</option><option value="auditor">Auditor</option><option value="viewer">Viewer</option><option value="cashier">Cashier</option><option value="super-admin">Super-admin</option></select>
             <button type="button" id="demo-go" style="padding:8px 14px;border-radius:8px;border:none;background:#0F172A;color:#fff;cursor:pointer">Demo kirish</button>
           </div>
         </div>` : "";

    viewEl.innerHTML = `
      <h2 style="margin-top:0">${tr("login_title")}</h2>
      <form id="login-form">
        <div class="auth-field"><label for="l-ident">${tr("email_or_phone")}</label><input id="l-ident" name="username" autocomplete="username" required /></div>
        <div class="auth-field"><label for="l-pw">${tr("password")}</label>
          <div class="pw-wrap"><input id="l-pw" name="password" type="password" autocomplete="current-password" required />
          <button type="button" class="pw-toggle" data-target="l-pw">${tr("show")}</button></div>
        </div>
        <div class="auth-field"><label for="l-totp">2FA kod (agar yoqilgan bo'lsa)</label><input id="l-totp" inputmode="numeric" autocomplete="one-time-code" /></div>
        <div class="auth-field"><label style="display:flex;gap:8px;align-items:center;font-weight:400"><input type="checkbox" id="l-rem" style="width:auto" /> ${tr("remember")}</label></div>
        <button type="submit" class="btn-primary-lg">${tr("submit_login")}</button>
      </form>
      ${demoHtml}
      <div class="nav-links"><a href="/register">Ro'yxatdan o'tish</a><a href="/forgot-password">Parolni unutdingizmi?</a></div>`;
    wirePasswordToggles();

    document.getElementById("login-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await apiCall("/api/v2/auth/login-v2", {
          method: "POST",
          body: JSON.stringify({
            identifier: document.getElementById("l-ident").value,
            password: document.getElementById("l-pw").value,
            remember_me: document.getElementById("l-rem").checked,
            totp_code: document.getElementById("l-totp").value || null,
          }),
        });
        localStorage.setItem("kn_access_token", res.access_token);
        window.location.href = params.get("next") || "/";
      } catch (err) { showAlert(err.message, false); }
    });
    const demoBtn = document.getElementById("demo-go");
    if (demoBtn) {
      demoBtn.addEventListener("click", async () => {
        const role = document.getElementById("demo-role").value;
        const r = await apiCall(`/api/v2/auth/demo-login?role=${encodeURIComponent(role)}`, { method: "POST" });
        localStorage.setItem("kn_access_token", r.access_token);
        window.location.href = params.get("next") || "/";
      });
    }
  }

  render();
})();
