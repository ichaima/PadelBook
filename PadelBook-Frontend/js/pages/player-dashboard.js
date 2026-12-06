document.addEventListener("DOMContentLoaded", async () => {
  const { esc, fmt, fmtDate, levelLabel, openPlayerProfile, toast } = window.PBUI;
  const ico = window.PBIcons || {};

  const dateEyebrow = document.querySelector(".welcome-row .eyebrow");
  if (dateEyebrow) {
    dateEyebrow.textContent = new Intl.DateTimeFormat("fr-FR", {
      weekday: "long", day: "numeric", month: "long", year: "numeric"
    }).format(new Date()).toUpperCase();
  }

  const statValues = document.querySelectorAll(".stats-grid .stat-card strong");
  const statNotes = document.querySelectorAll(".stats-grid .stat-card small");
  const nextBox = document.getElementById("next-reservation-box");
  const suggestionsBox = document.getElementById("suggested-clubs-box");
  const matchesBox = document.getElementById("open-matches-box");
  const matchesBadge = document.getElementById("open-matches-count");
  const pendingBanner = document.getElementById("dashboard-pending-banner");

  try {
    const [me, reservations, clubs, matches, myMatches] = await Promise.all([
      UserService.getMe(),
      ReservationService.getAll(),
      CourtService.getClubs(),
      MatchService.getAll(),
      MatchService.getMine()
    ]);

    const h1 = document.querySelector(".welcome-row h1");
    if (h1 && me.first_name) h1.innerHTML = `Bonjour, <em>${esc(me.first_name)}.</em>`;

    const stats = me.stats || { upcoming_reservations: 0, matches_played: 0, hours_played: 0 };
    if (statValues[0]) statValues[0].textContent = String(stats.upcoming_reservations).padStart(2, "0");
    if (statNotes[0]) statNotes[0].textContent = stats.upcoming_reservations ? "Confirmées à venir" : "Aucune à venir";
    if (statValues[1]) statValues[1].textContent = String(stats.matches_played).padStart(2, "0");
    if (statValues[2]) statValues[2].textContent = `${fmt(stats.hours_played)} h`;
    if (statValues[3]) statValues[3].textContent = `${fmt(me.skill_rating || 3.0)} ★`;
    if (statNotes[3]) statNotes[3].textContent = `${levelLabel(me.skill_level)} · ${me.rating_count || 0} avis`;

    // Pending match requests or pending post-match evaluations alert
    const pendingReqs = myMatches.filter((m) => m.organizer_id === me.id && m.pending_requests?.length)
      .reduce((acc, m) => acc + m.pending_requests.length, 0);
    const toRate = myMatches.filter((m) => m.can_rate && m.players.some((p) => p.id !== me.id && !m.rated_user_ids.includes(p.id))).length;
    if (pendingBanner && (pendingReqs > 0 || toRate > 0)) {
      pendingBanner.classList.remove("hidden");
      const parts = [];
      if (pendingReqs > 0) parts.push(`${pendingReqs} demande${pendingReqs > 1 ? "s" : ""} pour rejoindre vos matchs`);
      if (toRate > 0) parts.push(`${toRate} match${toRate > 1 ? "s" : ""} terminé${toRate > 1 ? "s" : ""} à évaluer`);
      pendingBanner.innerHTML = `<div>
          <strong>${ico.bell || ""} Action requise : ${esc(parts.join(" · "))}</strong>
          <small>Consultez les profils des joueurs, acceptez/refusez les demandes ou notez vos partenaires.</small>
        </div>
        <a class="btn btn-primary btn-sm" href="matches.html">Ouvrir Matchs →</a>`;
    }

    const upcoming = reservations
      .filter((r) => r.phase === "upcoming")
      .sort((a, b) => a.start_at.localeCompare(b.start_at));
    if (nextBox) {
      if (upcoming.length) {
        const r = upcoming[0];
        const d = new Date(`${r.date}T00:00:00`);
        const dayNum = String(d.getDate()).padStart(2, "0");
        const monthShort = new Intl.DateTimeFormat("fr-FR", { month: "short" }).format(d).toUpperCase();
        nextBox.innerHTML = `<article class="booking-feature">
          <div class="booking-date"><strong>${dayNum}</strong><span>${esc(monthShort)}</span></div>
          <div class="booking-info">
            <h3>${esc(r.club.name)} — ${esc(r.court.name)}</h3>
            <p>${esc(fmtDate(r.date))} · ${esc(r.start_time)} – ${esc(r.end_time)} · ${esc(r.club.location)}</p>
            <span class="status-pill confirmed">Confirmée</span>
          </div>
          <div class="booking-price"><strong>${fmt(r.total_price)} TND</strong><small>${esc(r.reference)}</small></div>
        </article>`;
      } else {
        nextBox.innerHTML = `<div class="empty-state" style="padding:24px 12px">
          <strong>Aucune réservation à venir</strong>
          <p class="muted">Choisissez un club et réservez votre prochain créneau.</p>
          <a class="btn btn-outline btn-sm" href="courts.html">Explorer les terrains</a>
        </div>`;
      }
    }

    if (suggestionsBox) {
      suggestionsBox.innerHTML = clubs.slice(0, 3).map((c, idx) => `
        <a class="mini-court" href="court-details.html?club_id=${c.id}" style="text-decoration:none;color:inherit">
          <div class="court-thumb ${idx % 2 === 0 ? "thumb-one" : "thumb-two"}"></div>
          <div><strong>${esc(c.name)}</strong><small>${esc(c.location)} · Dès ${fmt(c.price_from)} TND/h</small></div>
          <span class="rating">${c.active_courts_count} courts →</span>
        </a>`).join("") || '<p class="muted">Aucun club disponible.</p>';
    }

    if (matchesBadge) matchesBadge.textContent = `${matches.length} actif${matches.length > 1 ? "s" : ""}`;
    if (matchesBox) {
      if (matches.length) {
        matchesBox.innerHTML = matches.slice(0, 3).map((m) => {
          const chips = m.players.map((p) => `<button type="button" class="player-chip view-player" data-uid="${p.id}" style="padding:2px 7px 2px 4px;font-size:.69rem">
            <span class="chip-av" style="width:19px;height:19px;font-size:.55rem">${esc(p.initials)}</span>
            <span>${esc(p.first_name)}</span>
            <span class="chip-rating">★ ${fmt(p.skill_rating)}</span>
          </button>`).join("");
          const btnLabel = m.organizer_id === me.id
            ? (m.pending_count ? `Gérer (${m.pending_count} demande${m.pending_count > 1 ? "s" : ""})` : "Organisateur · Voir")
            : m.my_status === "pending"
              ? "Demande en attente"
              : m.joined ? "Inscrit · Voir" : "Voir & rejoindre";
          return `<div class="open-match">
            <div class="match-top"><span class="level-tag">${esc(levelLabel(m.skill_level))}</span>
              <span class="spots">${m.spots_left} place${m.spots_left > 1 ? "s" : ""}</span></div>
            <h3>${esc(m.name)}</h3>
            <p>${esc(m.club.name)} · ${esc(fmtDate(m.date))} · ${esc(m.start_time)}</p>
            <div class="player-chips">${chips}</div>
            <a class="btn btn-outline btn-full" href="matches.html?match_id=${m.id}">${btnLabel}</a>
          </div>`;
        }).join("");
      } else {
        matchesBox.innerHTML = `<div class="empty-state" style="padding:20px 10px">
          <strong>Aucun match ouvert</strong>
          <p class="muted">Créez le premier match de la semaine !</p>
          <a class="btn btn-outline btn-sm" href="matches.html">Créer un match</a>
        </div>`;
      }
    }

    matchesBox?.addEventListener("click", (e) => {
      const chip = e.target.closest(".view-player");
      if (chip) openPlayerProfile(Number(chip.dataset.uid));
    });
  } catch (err) {
    toast(err.message, true);
  }
});
