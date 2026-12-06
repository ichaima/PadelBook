(() => {
  const rawArea = document.body.dataset.area || "player";
  const active = document.body.dataset.page;
  const ico = window.PBIcons || {};

  let currentUser = null;
  if (window.AuthService) {
    currentUser = AuthService.requireAuth(rawArea === "admin" ? "admin" : null);
    if (!currentUser) return;
    if (rawArea !== "admin" && currentUser.role === "admin" && ["dashboard", "reservations", "matches", "courts", "leaderboard"].includes(active)) {
      location.href = "admin/dashboard.html";
      return;
    }
  }

  const isAdmin = rawArea === "admin" || (active === "profile" && currentUser?.role === "admin");
  document.body.dataset.area = isAdmin ? "admin" : "player";

  const playerLinks = [
    ["dashboard", ico.home || "", "Accueil", "dashboard.html"],
    ["courts", ico.mapPin || "", "Terrains", "courts.html"],
    ["matches", ico.users || "", "Matchs", "matches.html"],
    ["reservations", ico.calendar || "", "Réservations", "reservations.html"],
    ["leaderboard", ico.trophy || "", "Classement", "leaderboard.html"]
  ];

  const adminLinks = [
    ["dashboard", ico.barChart || "", "Vue d'ensemble", "dashboard.html"],
    ["courts", ico.mapPin || "", "Terrains & Créneaux", "courts.html"],
    ["reservations", ico.calendar || "", "Réservations", "reservations.html"],
    ["payments", ico.creditCard || "", "Paiements en ligne", "payments.html"],
    ["users", ico.users || "", "Joueurs & Comptes", "users.html"]
  ];

  const sidebar = document.getElementById("sidebar");
  const topbar = document.querySelector(".app-topbar");
  const isRootSubdirAdmin = rawArea === "admin";
  const prefixAdmin = isRootSubdirAdmin ? "" : "admin/";
  const prefixPlayer = isRootSubdirAdmin ? "../" : "";

  if (!isAdmin) {
    sidebar?.remove();
    if (topbar) {
      topbar.className = "player-topnav";
      topbar.innerHTML = `
        <div class="player-topnav-inner">
          <a class="brand" href="dashboard.html">
            <span class="brand-mark">${ico.logo || "P"}</span>
            <span class="brand-word">padel<span class="brand-accent">book</span></span>
          </a>
          <nav class="player-nav-links" aria-label="Navigation principale">
            ${playerLinks.map(([id, icon, label, url]) => `<a class="player-nav-link ${active === id ? "active" : ""}" href="${url}">${icon}<span>${label}</span></a>`).join("")}
          </nav>
          <div class="topbar-actions">
            <button class="icon-btn notification-btn" aria-label="Notifications"></button>
            <a class="topbar-user ${active === "profile" ? "active" : ""}" href="profile.html" title="Mon profil">
              <span class="user-avatar">--</span>
              <span><strong>Chargement…</strong><small>Joueur</small></span>
            </a>
            <button class="btn btn-ghost btn-sm" id="logout-link" type="button" title="Déconnexion" style="padding:7px 9px">${ico.logOut || "↪"}</button>
            <button class="mobile-menu-toggle" id="player-mobile-toggle" aria-label="Menu">${ico.menu || "☰"}</button>
          </div>
        </div>
        <div class="player-mobile-drawer" id="player-mobile-drawer">
          ${playerLinks.map(([id, icon, label, url]) => `<a class="player-nav-link ${active === id ? "active" : ""}" href="${url}">${icon}<span>${label}</span></a>`).join("")}
          <a class="player-nav-link ${active === "profile" ? "active" : ""}" href="profile.html">${ico.user || ""}<span>Mon profil</span></a>
        </div>`;

      document.getElementById("player-mobile-toggle")?.addEventListener("click", () => {
        document.getElementById("player-mobile-drawer")?.classList.toggle("open");
      });
    }
  } else {
    if (sidebar) {
      sidebar.innerHTML = `
        <a class="brand" href="${prefixAdmin}dashboard.html">
          <span class="brand-mark">${ico.logo || "P"}</span>
          <span class="brand-word">padel<span class="brand-accent">book</span></span>
        </a>
        <span class="sidebar-label">ADMINISTRATION</span>
        <nav class="sidebar-nav">
          ${adminLinks.map(([id, icon, label, url]) => `<a class="sidebar-link ${active === id ? "active" : ""}" href="${prefixAdmin}${url}">${icon}<span>${label}</span></a>`).join("")}
        </nav>
        <div class="sidebar-bottom">
          <div class="sidebar-help">
            <strong>Espace gestion</strong>
            <p>Paiements 100 % en ligne et suivi temps réel de vos clubs.</p>
          </div>
          <a class="sidebar-link sidebar-logout" href="${prefixPlayer}login.html" id="logout-link">
            ${ico.logOut || ""}<span>Déconnexion</span>
          </a>
        </div>`;
    }

    const breadcrumb = document.querySelector(".topbar-breadcrumb");
    if (breadcrumb) {
      const pageTitles = {
        dashboard: "Vue d'ensemble",
        users: "Joueurs & Comptes",
        courts: "Terrains & Créneaux",
        reservations: "Réservations",
        payments: "Paiements en ligne",
        profile: "Mon profil"
      };
      breadcrumb.innerHTML = `Espace administrateur <span>/</span> ${pageTitles[active] || "Administration"}`;
    }
    const mobileToggle = document.getElementById("sidebar-toggle");
    if (mobileToggle && ico.menu) mobileToggle.innerHTML = ico.menu;
  }

  document.getElementById("logout-link")?.addEventListener("click", (e) => {
    e.preventDefault();
    if (window.AuthService) AuthService.logout();
    else location.href = isRootSubdirAdmin ? "../login.html" : "login.html";
  });

  const updateTopbarUser = (user) => {
    if (!user) return;
    const topUser = document.querySelector(".topbar-user");
    if (!topUser) return;
    if (isAdmin && isRootSubdirAdmin) topUser.setAttribute("href", "../profile.html");
    const initials = `${(user.first_name || "U")[0]}${(user.last_name || "")[0] || ""}`.toUpperCase();
    const avatar = topUser.querySelector(".user-avatar");
    const nameEl = topUser.querySelector("strong");
    const roleEl = topUser.querySelector("small");
    if (avatar) avatar.textContent = initials;
    if (nameEl) nameEl.textContent = `${user.first_name} ${user.last_name}`.trim();
    if (roleEl) {
      roleEl.textContent = user.role === "admin"
        ? "Administrateur"
        : `★ ${Number(user.skill_rating || 3).toFixed(1)}`;
    }
  };

  if (window.AuthService) {
    updateTopbarUser(currentUser);
    AuthService.fetchMe().then(updateTopbarUser).catch(() => {});
  }

  // Notifications popover
  const notifBtn = document.querySelector(".notification-btn");
  if (notifBtn && window.Api) {
    notifBtn.innerHTML = `${ico.bell || ""}<span class="notif-badge" style="display:none">0</span>`;
    const badge = notifBtn.querySelector(".notif-badge");

    const pop = document.createElement("div");
    pop.className = "panel notif-popover";
    notifBtn.parentElement.style.position = "relative";
    notifBtn.parentElement.append(pop);

    const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    const kindMeta = {
      match_request: ["Demande", "warn"],
      match_accepted: ["Accepté", "ok"],
      match_rejected: ["Refusé", ""],
      match_chat: ["Message", ""],
      rating_received: ["Évaluation", "ok"],
      reservation: ["Réservation", "ok"],
      cancellation: ["Annulation", "warn"],
      payment: ["Paiement", "ok"]
    };

    const resolveLink = (link) => {
      if (!link) return null;
      return isRootSubdirAdmin ? `../${link}` : link;
    };

    const loadNotifs = async () => {
      try {
        const data = await Api.get("/notifications");
        if (badge) {
          badge.textContent = data.unread_count > 9 ? "9+" : String(data.unread_count);
          badge.style.display = data.unread_count > 0 ? "inline-flex" : "none";
        }
        pop.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
          <strong>Notifications (${data.unread_count})</strong>
          ${data.unread_count ? '<button class="text-link" id="notif-read-all" type="button" style="background:none;border:0;padding:0">Tout lire</button>' : ""}
        </div>` + (data.items.length
          ? data.items.slice(0, 12).map((n) => {
              const [kLabel, kCls] = kindMeta[n.kind] || ["Info", ""];
              const profileBtn = (n.kind === "match_request" && n.related_user_id && window.PBUI?.openPlayerProfile)
                ? `<button type="button" class="text-link notif-profile-btn" data-uid="${n.related_user_id}" style="font-size:.73rem;background:none;border:0;padding:0">Voir profil →</button>`
                : "";
              return `<div class="notif-item ${n.is_read ? "" : "unread"}" data-nid="${n.id}" data-link="${esc(n.link || "")}">
                <div class="notif-item-head">
                  <span style="font-weight:700;font-size:.82rem">${esc(n.title)}</span>
                  <span class="notif-kind ${kCls}">${esc(kLabel)}</span>
                </div>
                <div class="muted" style="font-size:.77rem;line-height:1.45">${esc(n.message)}</div>
                ${profileBtn ? `<div style="margin-top:5px">${profileBtn}</div>` : ""}
              </div>`;
            }).join("")
          : '<p class="muted" style="font-size:.84rem;margin:8px 0 0">Aucune notification pour le moment.</p>');
      } catch {
        /* ignore if not logged in */
      }
    };

    notifBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = pop.style.display === "block";
      pop.style.display = open ? "none" : "block";
      if (!open) loadNotifs();
    });

    pop.addEventListener("click", async (e) => {
      const profBtn = e.target.closest(".notif-profile-btn");
      if (profBtn) {
        e.stopPropagation();
        pop.style.display = "none";
        window.PBUI?.openPlayerProfile(Number(profBtn.dataset.uid));
        return;
      }
      if (e.target.id === "notif-read-all") {
        await Api.post("/notifications/read-all", {});
        loadNotifs();
        return;
      }
      const row = e.target.closest("[data-nid]");
      if (row) {
        await Api.patch(`/notifications/${row.dataset.nid}/read`, {}).catch(() => {});
        const target = resolveLink(row.dataset.link);
        if (target) {
          location.href = target;
          return;
        }
        loadNotifs();
      }
    });

    document.addEventListener("click", (e) => {
      if (!pop.contains(e.target) && !notifBtn.contains(e.target)) pop.style.display = "none";
    });

    window.addEventListener("focus", loadNotifs);
    window.PBRefreshNotifications = loadNotifs;
    loadNotifs();
  }
})();
