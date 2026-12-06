window.ReservationService = {
  getAll() { return Api.get("/reservations"); },
  create(payload) { return Api.post("/reservations", payload); },
  cancel(id) { return Api.delete(`/reservations/${id}`); }
};