window.PaymentService = {
  create(payload) { return Api.post("/payments", payload); },
  getAll() { return Api.get("/payments"); },
  validatePromo(code, amount) { return Api.post("/payments/validate-promo", { code, amount }); }
};
