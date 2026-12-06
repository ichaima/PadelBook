window.AuthService = {
  _store(data) {
    const cfg = window.PADELBOOK_CONFIG;
    if (data.access_token) localStorage.setItem(cfg.TOKEN_KEY, data.access_token);
    if (data.refresh_token) localStorage.setItem(cfg.REFRESH_TOKEN_KEY, data.refresh_token);
    if (data.user) localStorage.setItem(cfg.USER_KEY, JSON.stringify(data.user));
    return data.user;
  },

  async login(email, password) {
    return this._store(await Api.post("/auth/login", { email, password }));
  },

  async register(payload) {
    return this._store(await Api.post("/auth/register", payload));
  },

  async fetchMe() {
    const user = await Api.get("/auth/me");
    localStorage.setItem(window.PADELBOOK_CONFIG.USER_KEY, JSON.stringify(user));
    return user;
  },

  currentUser() {
    try { return JSON.parse(localStorage.getItem(window.PADELBOOK_CONFIG.USER_KEY)); } catch { return null; }
  },

  isAuthenticated() {
    return Boolean(localStorage.getItem(window.PADELBOOK_CONFIG.TOKEN_KEY));
  },

  homeUrl(user = this.currentUser()) {
    const inAdmin = location.pathname.includes("/pages/admin/");
    if (user?.role === "admin") return inAdmin ? "dashboard.html" : "admin/dashboard.html";
    return inAdmin ? "../dashboard.html" : "dashboard.html";
  },

  requireAuth(requiredRole = null) {
    if (!this.isAuthenticated()) {
      this.logout();
      return null;
    }
    const user = this.currentUser();
    if (requiredRole && user && user.role !== requiredRole) {
      location.href = this.homeUrl(user);
      return null;
    }
    return user;
  },

  async logout() {
    const cfg = window.PADELBOOK_CONFIG;
    const token = localStorage.getItem(cfg.TOKEN_KEY);
    if (token) {
      try {
        await fetch(`${cfg.API_BASE_URL}/auth/logout`, {
          method: "POST",
          headers: { Authorization: `Bearer ${token}` }
        });
      } catch {
        /* ignore network errors on logout */
      }
    }
    localStorage.removeItem(cfg.TOKEN_KEY);
    localStorage.removeItem(cfg.REFRESH_TOKEN_KEY);
    localStorage.removeItem(cfg.USER_KEY);
    location.href = location.pathname.includes("/pages/admin/") ? "../login.html" : "login.html";
  }
};
