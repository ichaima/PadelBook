document.querySelector(".mobile-menu-toggle")?.addEventListener("click", () => {
 const nav = document.querySelector(".public-nav");
 let menu = nav.querySelector(".mobile-nav");
 if (!menu) { menu = document.createElement("div"); menu.className = "mobile-nav"; menu.innerHTML = '<a href="#how">Comment ça marche</a><a href="pages/courts.html">Terrains</a><a href="pages/matches.html">Matchs</a><a href="pages/login.html">Connexion</a>'; nav.append(menu); }
 menu.classList.toggle("open");
});