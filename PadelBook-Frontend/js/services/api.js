/* Centralized REST client. All API calls pass through this file. */
window.Api = {
  _refreshPromise: null,

  _loginPath() {
    return location.pathname.includes("/pages/admin/") ? "../login.html" : "login.html";
  },

  async _tryRefresh() {
    const cfg = window.PADELBOOK_CONFIG;
    const refreshToken = localStorage.getItem(cfg.REFRESH_TOKEN_KEY);
    if (!refreshToken) return false;
    if (!this._refreshPromise) {
      this._refreshPromise = (async () => {
        try {
          const res = await fetch(`${cfg.API_BASE_URL}/auth/refresh`, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              Authorization: `Bearer ${refreshToken}`
            }
          });
          if (!res.ok) return false;
          const data = await res.json();
          if (!data?.access_token) return false;
          localStorage.setItem(cfg.TOKEN_KEY, data.access_token);
          if (data.user) localStorage.setItem(cfg.USER_KEY, JSON.stringify(data.user));
          return true;
        } catch {
          return false;
        } finally {
          this._refreshPromise = null;
        }
      })();
    }
    return this._refreshPromise;
  },

  _clearAuthAndRedirect() {
    const cfg = window.PADELBOOK_CONFIG;
    localStorage.removeItem(cfg.TOKEN_KEY);
    localStorage.removeItem(cfg.REFRESH_TOKEN_KEY);
    localStorage.removeItem(cfg.USER_KEY);
    if (!location.pathname.endsWith("login.html") && !location.pathname.endsWith("register.html")) {
      location.href = this._loginPath();
    }
  },

  async request(path, options = {}, _retried = false) {
    const cfg = window.PADELBOOK_CONFIG;
    const token = localStorage.getItem(cfg.TOKEN_KEY);
    const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
    if (token) headers.Authorization = `Bearer ${token}`;

    const response = await fetch(`${cfg.API_BASE_URL}${path}`, { ...options, headers });

    if (response.status === 401 && !_retried && !path.startsWith("/auth/login") && !path.startsWith("/auth/register") && !path.startsWith("/auth/refresh")) {
      const refreshed = await this._tryRefresh();
      if (refreshed) return this.request(path, options, true);
      this._clearAuthAndRedirect();
    }

    const payload = response.status === 204 ? null : await response.json().catch(() => null);
    if (!response.ok) {
      let msg = payload?.message || payload?.error || `Erreur API (${response.status})`;
      if (payload?.details && typeof payload.details === "object") {
        const firstField = Object.entries(payload.details)[0];
        if (firstField) msg = `${msg} (${firstField[0]} : ${firstField[1]})`;
      }
      const err = new Error(msg);
      err.status = response.status;
      err.code = payload?.error;
      err.details = payload?.details;
      throw err;
    }
    return payload;
  },

  async download(path, filename) {
    const cfg = window.PADELBOOK_CONFIG;
    const token = localStorage.getItem(cfg.TOKEN_KEY);
    const headers = token ? { Authorization: `Bearer ${token}` } : {};
    const response = await fetch(`${cfg.API_BASE_URL}${path}`, { headers });
    if (response.status === 401) {
      const refreshed = await this._tryRefresh();
      if (refreshed) return this.download(path, filename);
      this._clearAuthAndRedirect();
      throw new Error("Authentification requise.");
    }
    if (!response.ok) throw new Error(`Erreur export (${response.status})`);
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.append(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },

  get(path) { return this.request(path); },
  post(path, data) { return this.request(path, { method: "POST", body: JSON.stringify(data) }); },
  put(path, data) { return this.request(path, { method: "PUT", body: JSON.stringify(data) }); },
  patch(path, data) { return this.request(path, { method: "PATCH", body: JSON.stringify(data) }); },
  delete(path) { return this.request(path, { method: "DELETE" }); }
};
