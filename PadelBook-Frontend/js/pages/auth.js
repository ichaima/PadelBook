document.addEventListener("DOMContentLoaded", () => {
  const login = document.getElementById("login-form");
  const register = document.getElementById("register-form");
  const errBox = document.getElementById("auth-error");

  const showError = (msg) => {
    if (!errBox) { alert(msg); return; }
    errBox.textContent = msg;
    errBox.hidden = false;
  };
  const clearError = () => {
    if (errBox) { errBox.textContent = ""; errBox.hidden = true; }
  };

  login?.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearError();
    const btn = login.querySelector("button[type=submit]");
    const label = btn.innerHTML;
    btn.disabled = true;
    btn.textContent = "Connexion...";
    try {
      const user = await AuthService.login(login.email.value.trim(), login.password.value);
      location.href = user.role === "admin" ? "admin/dashboard.html" : "dashboard.html";
    } catch (err) {
      showError(err.message);
      btn.disabled = false;
      btn.innerHTML = label;
    }
  });

  register?.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearError();
    const btn = register.querySelector("button[type=submit]");
    const label = btn.innerHTML;
    const data = Object.fromEntries(new FormData(register).entries());
    btn.disabled = true;
    btn.textContent = "Création du compte...";
    try {
      await AuthService.register(data);
      location.href = "dashboard.html";
    } catch (err) {
      showError(err.message);
      btn.disabled = false;
      btn.innerHTML = label;
    }
  });

  document.getElementById("fill-demo-player")?.addEventListener("click", () => {
    if (!login) return;
    login.email.value = "joueur@padelbook.tn";
    login.password.value = "Joueur1234";
    clearError();
  });

  document.getElementById("forgot-password")?.addEventListener("click", (e) => {
    e.preventDefault();
    showError("Pour réinitialiser votre mot de passe, veuillez contacter l'administrateur du club.");
  });
});
