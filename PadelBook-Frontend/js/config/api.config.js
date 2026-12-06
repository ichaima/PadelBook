/* Local dev static server -> Flask :5000; behind Nginx/ALB in AWS -> relative /api */
const isLocalHost = window.location.hostname === "127.0.0.1" || window.location.hostname === "localhost";
const isLocalStaticDev = isLocalHost && !["", "80", "443", "5000"].includes(window.location.port);

window.PADELBOOK_CONFIG = {
  API_BASE_URL: isLocalStaticDev ? `http://${window.location.hostname}:5000/api` : "/api",
  USE_MOCK_DATA: false,
  TOKEN_KEY: "padelbook_access_token",
  REFRESH_TOKEN_KEY: "padelbook_refresh_token",
  USER_KEY: "padelbook_user"
};
