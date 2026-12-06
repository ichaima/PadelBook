document.addEventListener("DOMContentLoaded", async () => {
  const { esc, fmt, levelLabel, openPlayerProfile, toast } = window.PBUI;
  const podium = document.getElementById("leaderboard-podium");
  const tbody = document.getElementById("leaderboard-tbody");
  const searchInput = document.getElementById("lb-search");
  const levelSelect = document.getElementById("lb-level");

  let allPlayers = [];

  const render = () => {
    const q = (searchInput?.value || "").trim().toLowerCase();
    const lvl = levelSelect?.value || "";
    const filtered = allPlayers.filter((p) => {
      const mQ = !q || p.full_name.toLowerCase().includes(q) || (p.city || "").toLowerCase().includes(q);
      const mL = !lvl || p.skill_level === lvl;
      return mQ && mL;
    });

    if (podium) {
      const top3 = filtered.slice(0, 3);
      podium.innerHTML = top3.map((p, idx) => `<article class="podium-card ${idx === 0 ? "first" : ""} view-player" data-uid="${p.id}">
        <span class="podium-rank">#${p.rank}</span>
        <div class="profile-modal-av" style="margin:0 auto 10px;width:54px;height:54px;font-size:1.05rem">${esc(p.initials)}</div>
        <h3 style="margin:0 0 2px">${esc(p.full_name)}</h3>
        <p class="muted" style="font-size:.76rem;margin:0 0 10px">${esc(p.city || "Tunisie")} · ${esc(levelLabel(p.skill_level))}</p>
        <span class="rating-pill">★ ${fmt(p.skill_rating)} / 5 (${p.rating_count} avis)</span>
      </article>`).join("");
    }

    if (!filtered.length) {
      tbody.innerHTML = '<tr><td colspan="7" class="muted">Aucun joueur trouvé.</td></tr>';
      return;
    }

    tbody.innerHTML = filtered.map((p) => `<tr>
      <td><strong>#${p.rank}</strong></td>
      <td><strong>${esc(p.full_name)}</strong><small>${p.rating_count} évaluation(s)</small></td>
      <td>${esc(p.city || "—")}</td>
      <td><span class="level-tag">${esc(levelLabel(p.skill_level).toUpperCase())}</span></td>
      <td>${p.matches_played}</td>
      <td><span class="rating-pill">★ ${fmt(p.skill_rating)}</span></td>
      <td><button type="button" class="btn btn-outline btn-sm view-player" data-uid="${p.id}">Voir profil</button></td>
    </tr>`).join("");
  };

  try {
    allPlayers = await UserService.getLeaderboard();
    render();
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" class="muted">${esc(err.message)}</td></tr>`;
    toast(err.message, true);
  }

  [searchInput, levelSelect].forEach((el) => el?.addEventListener("input", render));

  document.addEventListener("click", (e) => {
    const target = e.target.closest(".view-player");
    if (target) openPlayerProfile(Number(target.dataset.uid));
  });
});
