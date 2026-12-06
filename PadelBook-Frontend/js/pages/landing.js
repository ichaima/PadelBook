document.querySelector(".mobile-menu-toggle")?.addEventListener("click", () => {
  const nav = document.querySelector(".public-nav");
  let menu = nav.querySelector(".mobile-nav");
  if (!menu) {
    menu = document.createElement("div");
    menu.className = "mobile-nav";
    menu.innerHTML = '<a href="#how">Comment ça marche</a><a href="pages/login.html">Se connecter</a><a class="btn btn-primary btn-sm" href="pages/register.html">Créer un compte</a>';
    nav.append(menu);
  }
  menu.classList.toggle("open");
});
