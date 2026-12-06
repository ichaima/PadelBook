window.CourtService = {
  async getAll(params = {}) {
    if (window.PADELBOOK_CONFIG.USE_MOCK_DATA) return [];
    const query = new URLSearchParams(params).toString();
    return Api.get(`/courts${query ? `?${query}` : ""}`);
  },
  getById(id) { return Api.get(`/courts/${id}`); }
};