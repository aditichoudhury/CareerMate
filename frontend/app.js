/* App shell: hash-based view switching, auth gate. */
(function () {
  const loginScreen = document.getElementById("login-screen");
  const appRoot = document.getElementById("app");
  const viewRoot = document.getElementById("view-root");
  const logoutBtn = document.getElementById("logout-btn");

  const ROUTES = ["profile", "tailor", "interview", "applications"];
  const DEFAULT_ROUTE = "profile";
  let authEnabled = false;

  function setActiveNav(route) {
    document.querySelectorAll(".nav-item[data-route]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.route === route);
    });
  }

  function currentRoute() {
    const hash = location.hash.replace("#/", "");
    return ROUTES.includes(hash) ? hash : DEFAULT_ROUTE;
  }

  function renderRoute() {
    const route = currentRoute();
    setActiveNav(route);
    const renderer = window.views && window.views[route];
    if (renderer) {
      renderer(viewRoot);
    } else {
      viewRoot.innerHTML = "<p>View not found.</p>";
    }
  }

  function showApp() {
    loginScreen.classList.add("hidden");
    appRoot.classList.remove("hidden");
    logoutBtn.classList.toggle("hidden", !authEnabled);
    if (!location.hash) location.hash = "#/" + DEFAULT_ROUTE;
    renderRoute();
  }

  function showLogin() {
    appRoot.classList.add("hidden");
    loginScreen.classList.remove("hidden");
  }

  async function boot() {
    let status;
    try {
      status = await api.get("/auth/status");
    } catch (e) {
      // Backend unreachable — show a clear message instead of a blank screen.
      document.body.innerHTML =
        '<div class="login-screen"><div class="card login-card"><h2>Career Copilot</h2>' +
        '<p>Could not reach the backend API. If you are running this locally, start the backend ' +
        '(see README) and refresh. If the API lives on a different host, set it via ' +
        '<code>localStorage.setItem(\'cc_api_base\', \'https://your-api-host/api\')</code>.</p></div></div>';
      return;
    }
    authEnabled = !!status.auth_enabled;
    if (!authEnabled) {
      showApp();
      return;
    }
    // Auth enabled: try an authenticated call; 401 means we need to log in.
    try {
      await api.get("/profile");
      showApp();
    } catch (e) {
      showLogin();
    }
  }

  document.getElementById("login-btn").addEventListener("click", async () => {
    const pw = document.getElementById("login-password").value;
    const errEl = document.getElementById("login-error");
    errEl.classList.add("hidden");
    try {
      await api.post("/auth/login", { password: pw });
      showApp();
    } catch (e) {
      errEl.textContent = e.message || "Login failed.";
      errEl.classList.remove("hidden");
    }
  });
  document.getElementById("login-password").addEventListener("keydown", (e) => {
    if (e.key === "Enter") document.getElementById("login-btn").click();
  });

  logoutBtn.addEventListener("click", async () => {
    try { await api.post("/auth/logout"); } catch (e) { /* ignore */ }
    showLogin();
  });

  window.addEventListener("cc:unauthorized", () => showLogin());

  document.querySelectorAll(".nav-item[data-route]").forEach((btn) => {
    btn.addEventListener("click", () => { location.hash = "#/" + btn.dataset.route; });
  });
  window.addEventListener("hashchange", renderRoute);

  boot();
})();
