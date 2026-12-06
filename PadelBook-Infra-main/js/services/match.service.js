window.MatchService = {
  getAll() { return Api.get("/matches"); },
  create(payload) { return Api.post("/matches", payload); },
  join(id) { return Api.post(`/matches/${id}/join`, {}); }
};