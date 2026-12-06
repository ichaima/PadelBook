window.MatchService = {
  getAll(params = {}) {
    const query = new URLSearchParams(params).toString();
    return Api.get(`/matches${query ? `?${query}` : ""}`);
  },
  getMine() { return Api.get("/matches/mine"); },
  create(payload) { return Api.post("/matches", payload); },
  join(id, payload = {}) { return Api.post(`/matches/${id}/join`, payload); },
  leave(id) { return Api.delete(`/matches/${id}/join`); },
  acceptRequest(matchId, userId) { return Api.post(`/matches/${matchId}/requests/${userId}/accept`, {}); },
  rejectRequest(matchId, userId) { return Api.post(`/matches/${matchId}/requests/${userId}/reject`, {}); },
  rateParticipant(matchId, payload) { return Api.post(`/matches/${matchId}/rate`, payload); },
  getComments(matchId) { return Api.get(`/matches/${matchId}/comments`); },
  addComment(matchId, content) { return Api.post(`/matches/${matchId}/comments`, { content }); }
};
