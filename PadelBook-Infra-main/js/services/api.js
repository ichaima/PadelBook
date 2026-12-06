/* Centralized REST client. All API calls should pass through this file. */
window.Api = {
  async request(path, options = {}) {
    const config = window.PADELBOOK_CONFIG;
    const token = localStorage.getItem(config.TOKEN_KEY);
    const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
    if (token) headers.Authorization = `Bearer ${token}`;
    const response = await fetch(`${config.API_BASE_URL}${path}`, { ...options, headers });
    const payload = response.status === 204 ? null : await response.json().catch(() => null);
    if (!response.ok) throw new Error(payload?.message || payload?.error || `Erreur API (${response.status})`);
    return payload;
  },
  get(path) { return this.request(path); },
  post(path, data) { return this.request(path, { method: "POST", body: JSON.stringify(data) }); },
  put(path, data) { return this.request(path, { method: "PUT", body: JSON.stringify(data) }); },
  delete(path) { return this.request(path, { method: "DELETE" }); }
};