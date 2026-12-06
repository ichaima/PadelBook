document.addEventListener("DOMContentLoaded", () => {
 const login = document.getElementById("login-form");
 const register = document.getElementById("register-form");
 login?.addEventListener("submit", async e => {
  e.preventDefault(); const btn = login.querySelector("button[type=submit]"); btn.disabled = true; btn.textContent = "Connexion...";
  try { const user = await AuthService.login(login.email.value, login.password.value); location.href = user.role === "admin" ? "admin/dashboard.html" : "dashboard.html"; }
  catch(err) { alert(err.message); btn.disabled = false; btn.textContent = "Se connecter →"; }
 });
 register?.addEventListener("submit", async e => {
  e.preventDefault(); const data = Object.fromEntries(new FormData(register).entries());
  try { await AuthService.register(data); location.href = "dashboard.html"; }
  catch(err) { alert(err.message); }
 });
 document.getElementById("forgot-password")?.addEventListener("click", e => { e.preventDefault(); alert("La réinitialisation du mot de passe sera disponible après l'intégration du backend."); });
});