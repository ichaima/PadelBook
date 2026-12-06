(() => {
 const area = document.body.dataset.area || "player";
 const admin = area === "admin";
 const base = admin ? "" : "";
 const playerLinks = [
  ["dashboard","⌂","Vue d'ensemble","dashboard.html"],
  ["courts","⌖","Terrains","courts.html"],
  ["reservations","▣","Mes réservations","reservations.html"],
  ["matches","◉","Matchs","matches.html"],
  ["profile","♙","Mon profil","profile.html"]
 ];
 const adminLinks = [
  ["dashboard","⌂","Vue d'ensemble","dashboard.html"],
  ["users","♙","Utilisateurs","users.html"],
  ["courts","⌖","Terrains","courts.html"],
  ["reservations","▣","Réservations","reservations.html"],
  ["payments","◈","Paiements","payments.html"]
 ];
 const links = admin ? adminLinks : playerLinks;
 const active = document.body.dataset.page;
 const prefix = admin ? "" : "";
 const sidebar = document.getElementById("sidebar");
 if (!sidebar) return;
 sidebar.innerHTML = `<a class="brand" href="${admin ? '../../index.html' : '../index.html'}"><span class="brand-mark">P</span><span>padel<span class="brand-accent">book</span></span></a>
 <span class="sidebar-label">${admin ? "ADMINISTRATION" : "MENU PRINCIPAL"}</span>
 <nav class="sidebar-nav">${links.map(([id,icon,label,url])=>`<a class="sidebar-link ${active===id?'active':''}" href="${url}"><span class="nav-icon">${icon}</span>${label}</a>`).join("")}</nav>
 <div class="sidebar-bottom"><div class="sidebar-help"><strong>Besoin d'aide ?</strong><p>Notre équipe est là pour vous accompagner.</p></div><a class="sidebar-link sidebar-logout" href="${admin ? '../login.html' : 'login.html'}" id="logout-link"><span class="nav-icon">↪</span>Déconnexion</a></div>`;
 document.getElementById("logout-link")?.addEventListener("click", e => { e.preventDefault(); if(window.AuthService) AuthService.logout(); else location.href=e.currentTarget.href; });
})();