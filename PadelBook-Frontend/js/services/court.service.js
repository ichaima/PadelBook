window.CourtService = {
  getClubs(params = {}) {
    const query = new URLSearchParams(params).toString();
    return Api.get(`/clubs${query ? `?${query}` : ""}`);
  },
  getClub(id) { return Api.get(`/clubs/${id}`); },
  addReview(clubId, payload) { return Api.post(`/clubs/${clubId}/reviews`, payload); },
  getAll(params = {}) {
    const query = new URLSearchParams(params).toString();
    return Api.get(`/courts${query ? `?${query}` : ""}`);
  },
  getById(id) { return Api.get(`/courts/${id}`); },
  getAvailability(courtId, date, durationMinutes = 60) {
    return Api.get(`/courts/${courtId}/availability?date=${encodeURIComponent(date)}&duration_minutes=${durationMinutes}`);
  }
};
