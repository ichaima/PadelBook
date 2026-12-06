window.PaymentService = {
  create(payload) { return Api.post("/payments", payload); },
  getAll() { return Api.get("/payments"); }
};