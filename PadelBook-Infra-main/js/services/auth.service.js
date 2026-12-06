window.AuthService = {
  async login(email, password) {
    if (window.PADELBOOK_CONFIG.USE_MOCK_DATA) {
      const user = { id: 1, first_name: "Jean", last_name: "Dupont", email, role: email.toLowerCase().includes("admin") ? "admin" : "player" };
      localStorage.setItem(window.PADELBOOK_CONFIG.TOKEN_KEY, "demo-jwt-token");
      localStorage.setItem(window.PADELBOOK_CONFIG.USER_KEY, JSON.stringify(user));
      return user;
    }
    const data = await Api.post("/auth/login", { email, password });
    localStorage.setItem(window.PADELBOOK_CONFIG.TOKEN_KEY, data.access_token);
    localStorage.setItem(window.PADELBOOK_CONFIG.USER_KEY, JSON.stringify(data.user));
    return data.user;
  },
  async register(payload) {
    if (window.PADELBOOK_CONFIG.USE_MOCK_DATA) return this.login(payload.email, payload.password);
    return Api.post("/auth/register", payload);
  },
  currentUser() {
    try { return JSON.parse(localStorage.getItem(window.PADELBOOK_CONFIG.USER_KEY)); } catch { return null; }
  },
  logout() {
    localStorage.removeItem(window.PADELBOOK_CONFIG.TOKEN_KEY);
    localStorage.removeItem(window.PADELBOOK_CONFIG.USER_KEY);
    window.location.href = "login.html";
  }
};