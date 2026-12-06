window.AdminService = {
  _qs(params = {}) {
    const clean = Object.fromEntries(Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined));
    const q = new URLSearchParams(clean).toString();
    return q ? `?${q}` : "";
  },
  getStats(days = 7) { return Api.get(`/admin/stats?days=${days}`); },
  getUsers(params = {}) { return Api.get(`/admin/users${this._qs(params)}`); },
  createUser(payload) { return Api.post("/admin/users", payload); },
  updateUser(id, payload) { return Api.patch(`/admin/users/${id}`, payload); },
  getClubs(params = {}) { return Api.get(`/admin/clubs${this._qs(params)}`); },
  createClub(payload) { return Api.post("/admin/clubs", payload); },
  updateClub(id, payload) { return Api.put(`/admin/clubs/${id}`, payload); },
  getCourts(params = {}) { return Api.get(`/admin/courts${this._qs(params)}`); },
  createCourt(payload) { return Api.post("/admin/courts", payload); },
  updateCourt(id, payload) { return Api.put(`/admin/courts/${id}`, payload); },
  getReservations(params = {}) { return Api.get(`/admin/reservations${this._qs(params)}`); },
  cancelReservation(id) { return Api.delete(`/admin/reservations/${id}`); },
  exportReservations(params = {}) { return Api.download(`/admin/reservations/export${this._qs(params)}`, "reservations.csv"); },
  getPayments(params = {}) { return Api.get(`/admin/payments${this._qs(params)}`); },
  markPaymentPaid(id) { return Api.post(`/admin/payments/${id}/mark-paid`, {}); },
  refundPayment(id) { return Api.post(`/admin/payments/${id}/refund`, {}); },
  exportPayments(params = {}) { return Api.download(`/admin/payments/export${this._qs(params)}`, "payments.csv"); }
};
