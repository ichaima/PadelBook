window.UserService = {
  getMe() { return Api.get("/users/me"); },
  getPublicProfile(userId) { return Api.get(`/users/${userId}`); },
  getLeaderboard(params = {}) {
    const query = new URLSearchParams(params).toString();
    return Api.get(`/users/leaderboard${query ? `?${query}` : ""}`);
  },
  updateMe(payload) { return Api.put("/users/me", payload); },
  changePassword(payload) { return Api.put("/users/me/password", payload); },
  getNotifications() { return Api.get("/notifications"); },
  markNotificationRead(id) { return Api.patch(`/notifications/${id}/read`, {}); },
  markAllNotificationsRead() { return Api.post("/notifications/read-all", {}); }
};
