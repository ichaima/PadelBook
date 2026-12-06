document.addEventListener("DOMContentLoaded", async () => {
  const { esc, fmt, fmtDate, levelLabel, confirmAction, openPlayerProfile, openCheckoutModal, toast } = window.PBUI;
  const ico = window.PBIcons || {};
  const grid = document.getElementById("match-grid");
  const banner = document.getElementById("pending-requests-banner");
  const searchInput = document.getElementById("match-search");
  const levelSelect = document.getElementById("match-level");
  const zoneSelect = document.getElementById("match-zone");

  const createForm = document.getElementById("create-match-form");
  const courtSelect = document.getElementById("match-court-select");
  const dateInput = document.getElementById("match-date-input");
  const timeSelect = document.getElementById("match-time-select");

  const joinModal = document.getElementById("join-match-modal");
  const joinForm = document.getElementById("join-match-form");
  const joinMatchId = document.getElementById("join-match-id");
  const joinMatchTitle = document.getElementById("join-modal-title");
  const joinMatchMsg = document.getElementById("join-match-msg");

  const rateModal = document.getElementById("rate-match-modal");
  const rateForm = document.getElementById("rate-match-form");
  const rateMatchId = document.getElementById("rate-match-id");
  const rateModalTitle = document.getElementById("rate-modal-title");
  const ratePlayerSelect = document.getElementById("rate-player-select");
  const rateScoreInput = document.getElementById("rate-score-input");
  const rateImpInput = document.getElementById("rate-impression-input");
  const rateCommentInput = document.getElementById("rate-comment-input");

  const chatModal = document.getElementById("chat-match-modal");
  const chatForm = document.getElementById("chat-match-form");
  const chatMatchId = document.getElementById("chat-match-id");
  const chatTitle = document.getElementById("chat-modal-title");
  const chatBox = document.getElementById("chat-messages-box");
  const chatInput = document.getElementById("chat-message-input");

  const todayStr = new Date().toISOString().split("T")[0];
  if (dateInput) {
    dateInput.min = todayStr;
    if (!dateInput.value) dateInput.value = todayStr;
  }

  let openMatches = [];
  let myMatches = [];
  let courts = [];
  let activeTab = "open";
  const currentUser = AuthService.currentUser();
  const focusMatchId = Number(new URLSearchParams(location.search).get("match_id") || 0);

  const loadCreateSlots = async () => {
    if (!courtSelect?.value || !dateInput?.value || !timeSelect) return;
    timeSelect.innerHTML = '<option value="">Chargement des créneaux…</option>';
    try {
      const data = await Api.get(`/courts/${courtSelect.value}/availability?date=${dateInput.value}&duration_minutes=90`);
      const free = data.slots.filter((s) => s.available);
      timeSelect.innerHTML = `<option value="">${free.length ? "Choisir un créneau libre" : "Aucun créneau libre ce jour"}</option>`
        + free.map((s) => `<option value="${s.start_time}">${s.start_time} → ${s.end_time}</option>`).join("");
    } catch {
      timeSelect.innerHTML = '<option value="">Erreur de chargement</option>';
    }
  };

  const renderBanner = () => {
    if (!banner) return;
    const withPending = myMatches.filter((m) => m.organizer_id === currentUser?.id && m.pending_requests?.length);
    const totalPending = withPending.reduce((acc, m) => acc + m.pending_requests.length, 0);
    if (!totalPending) {
      banner.classList.add("hidden");
      banner.innerHTML = "";
      return;
    }
    banner.classList.remove("hidden");
    banner.innerHTML = `<div>
        <strong>${ico.bell || ""} ${totalPending} demande${totalPending > 1 ? "s" : ""} de participation en attente</strong>
        <small>Consultez le profil et le rating des joueurs avant d'accepter ou refuser.</small>
      </div>
      <button class="btn btn-primary btn-sm" id="jump-pending-btn" type="button">Gérer les demandes →</button>`;
    document.getElementById("jump-pending-btn")?.addEventListener("click", () => {
      switchTab("mine");
    });
  };

  const switchTab = (tab) => {
    activeTab = tab;
    document.querySelectorAll("[data-match-tabs] button").forEach((b) => {
      b.classList.toggle("active", b.dataset.mtab === tab);
    });
    renderMatches();
  };

  const listForCurrentTab = () => {
    const minePast = myMatches.filter((m) => m.is_past && m.status !== "cancelled");
    const mineUpcoming = myMatches.filter((m) => !m.is_past && m.status !== "cancelled");
    if (activeTab === "mine") return mineUpcoming;
    if (activeTab === "past") return minePast;
    return openMatches;
  };

  const renderCard = (m) => {
    const isOrganizer = currentUser && m.organizer_id === currentUser.id;
    const chips = m.players.map((p) => `
      <button type="button" class="player-chip view-player" data-uid="${p.id}" title="Voir le profil de ${esc(p.full_name)}">
        <span class="chip-av">${esc(p.initials)}</span>
        <span>${esc(p.first_name)}${p.is_organizer ? " · Org" : ""}</span>
        <span class="chip-rating">★ ${fmt(p.skill_rating)}</span>
      </button>`).join("");

    let actionBtn = "";
    if (m.is_past) {
      if (m.can_rate) {
        const unratedCount = m.players.filter((p) => p.id !== currentUser?.id && !m.rated_user_ids.includes(p.id)).length;
        actionBtn = unratedCount > 0
          ? `<button class="btn btn-primary btn-sm open-rate-modal" data-id="${m.id}">★ Évaluer (${unratedCount})</button>`
          : '<span class="status-pill confirmed">Tous évalués ✓</span>';
      } else {
        actionBtn = '<span class="status-pill completed">Terminé</span>';
      }
    } else if (isOrganizer) {
      actionBtn = '<span class="status-pill confirmed">Organisateur</span>';
    } else if (m.my_status === "accepted") {
      actionBtn = `<button class="btn btn-danger-outline btn-sm leave-match" data-id="${m.id}">Quitter</button>`;
    } else if (m.my_status === "pending") {
      actionBtn = `<button class="btn btn-outline btn-sm leave-match" data-id="${m.id}" title="Annuler votre demande">En attente · Annuler</button>`;
    } else if (m.my_status === "rejected") {
      actionBtn = '<span class="status-pill cancelled">Demande refusée</span>';
    } else if (m.spots_left === 0 || m.status === "full") {
      actionBtn = '<button class="btn btn-outline btn-sm" disabled>Complet</button>';
    } else {
      actionBtn = `<button class="btn btn-primary btn-sm open-join-modal" data-id="${m.id}" data-name="${esc(m.name)}">Demander à rejoindre</button>`;
    }

    let pendingHtml = "";
    if (isOrganizer && !m.is_past && m.pending_requests?.length) {
      pendingHtml = `<div class="requests-box">
        <div class="requests-box-title">
          <span>DEMANDES EN ATTENTE (${m.pending_requests.length})</span>
        </div>
        ${m.pending_requests.map((r) => `
          <div class="request-row">
            <div class="request-user">
              <div class="req-av">${esc(r.initials)}</div>
              <div>
                <strong>${esc(r.full_name)} · <span style="color:#B17C2E">★ ${fmt(r.skill_rating)}</span></strong>
                <small>${esc(levelLabel(r.skill_level))} (${r.rating_count} avis)${r.city ? ` · ${esc(r.city)}` : ""}</small>
                ${r.message ? `<small style="color:var(--text);margin-top:2px">« ${esc(r.message)} »</small>` : ""}
              </div>
            </div>
            <div class="request-actions">
              <button type="button" class="btn btn-outline btn-sm view-player" data-uid="${r.user_id}">Profil</button>
              <button type="button" class="btn btn-success-soft btn-sm accept-req" data-mid="${m.id}" data-uid="${r.user_id}" title="Accepter">${ico.check || "✓"}</button>
              <button type="button" class="btn btn-danger-outline btn-sm reject-req" data-mid="${m.id}" data-uid="${r.user_id}" title="Refuser">${ico.x || "✕"}</button>
            </div>
          </div>`).join("")}
      </div>`;
    }

    const spotsLabel = m.is_past
      ? "Terminé"
      : `${m.spots_left} place${m.spots_left > 1 ? "s" : ""} libre${m.spots_left > 1 ? "s" : ""}`;

    return `<article class="match-card ${focusMatchId === m.id ? "highlighted" : ""}" id="match-card-${m.id}">
      <div class="match-card-head">
        <span class="level-tag">${esc(levelLabel(m.skill_level).toUpperCase())}</span>
        <span class="spots">${spotsLabel} · ${fmt(m.price_per_player)} TND/j</span>
      </div>
      <h3>${esc(m.name)}</h3>
      <p>${ico.mapPin || ""} ${esc(m.club.name)} — ${esc(m.court.name)} (${m.court.surface === "indoor" ? "Indoor" : "Outdoor"}, ${esc(m.club.location)})</p>
      <p>${ico.clock || ""} ${esc(fmtDate(m.date))} · ${esc(m.start_time)} – ${esc(m.end_time)}</p>
      ${m.description ? `<div class="match-desc">${esc(m.description)}</div>` : ""}
      <div class="player-chips">${chips}</div>
      ${pendingHtml}
      <div class="match-card-foot" style="margin-top:auto;padding-top:12px;gap:8px;flex-wrap:wrap">
        <div style="display:flex;align-items:center;gap:8px">
          <small class="muted">${m.players.length}/${m.max_players} joueurs</small>
          ${m.joined ? `<button type="button" class="btn btn-outline btn-sm open-chat-modal" data-id="${m.id}" data-name="${esc(m.name)}" style="padding:4px 9px;font-size:.73rem">${ico.message || ""} (${m.comments_count || 0})</button>` : ""}
        </div>
        ${actionBtn}
      </div>
    </article>`;
  };

  const renderMatches = () => {
    const mineUpcoming = myMatches.filter((m) => !m.is_past && m.status !== "cancelled");
    const minePast = myMatches.filter((m) => m.is_past && m.status !== "cancelled");
    document.getElementById("tab-count-open").textContent = String(openMatches.length);
    document.getElementById("tab-count-mine").textContent = String(mineUpcoming.length);
    document.getElementById("tab-count-past").textContent = String(minePast.length);

    const norm = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
    const q = norm(searchInput?.value);
    const lvl = levelSelect?.value || "";
    const zone = zoneSelect?.value || "";

    const source = listForCurrentTab();
    const filtered = source.filter((m) => {
      const matchQ = !q || norm(`${m.name} ${m.club.name} ${m.club.location}`).includes(q);
      const matchLvl = !lvl || m.skill_level === lvl;
      const matchZone = !zone || m.club.location === zone;
      return matchQ && matchLvl && matchZone;
    });

    if (!filtered.length) {
      grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1">
        <strong>Aucun match dans cette vue</strong>
        <p class="muted">Modifiez vos filtres ou proposez un nouveau match avec le bouton ci-dessus.</p>
      </div>`;
      return;
    }
    grid.innerHTML = filtered.map(renderCard).join("");
  };

  const loadData = async () => {
    grid.innerHTML = '<p class="muted">Chargement des matchs…</p>';
    try {
      const [openList, mineList, courtList] = await Promise.all([
        MatchService.getAll(),
        MatchService.getMine(),
        courts.length ? Promise.resolve(courts) : CourtService.getAll()
      ]);
      openMatches = openList;
      myMatches = mineList;
      courts = courtList;

      if (zoneSelect && zoneSelect.options.length <= 1) {
        const zones = [...new Set(courts.map((c) => c.location))].sort();
        zoneSelect.innerHTML = '<option value="">Toutes les zones</option>' + zones.map((z) => `<option value="${esc(z)}">${esc(z)}</option>`).join("");
      }

      if (courtSelect && courtSelect.options.length === 0) {
        courtSelect.innerHTML = courts.map((c) => `<option value="${c.id}">${esc(c.club_name)} — ${esc(c.name)} (${c.surface}, ${c.price_per_hour} TND/h)</option>`).join("");
        loadCreateSlots();
      }

      if (focusMatchId) {
        const inMine = myMatches.some((m) => m.id === focusMatchId && !m.is_past);
        const inPast = myMatches.some((m) => m.id === focusMatchId && m.is_past);
        if (inPast) activeTab = "past";
        else if (inMine && myMatches.find((m) => m.id === focusMatchId)?.pending_requests?.length) activeTab = "mine";
        document.querySelectorAll("[data-match-tabs] button").forEach((b) => b.classList.toggle("active", b.dataset.mtab === activeTab));
      }

      renderBanner();
      renderMatches();
      window.PBRefreshNotifications?.();

      if (focusMatchId) {
        document.getElementById(`match-card-${focusMatchId}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    } catch (err) {
      grid.innerHTML = `<p class="muted">${esc(err.message)}</p>`;
      toast(err.message, true);
    }
  };

  document.querySelectorAll("[data-match-tabs] button").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.mtab));
  });
  [searchInput, levelSelect, zoneSelect].forEach((el) => {
    el?.addEventListener("input", renderMatches);
    el?.addEventListener("change", renderMatches);
  });
  document.getElementById("clear-match-filters")?.addEventListener("click", () => {
    if (searchInput) searchInput.value = "";
    if (levelSelect) levelSelect.value = "";
    if (zoneSelect) zoneSelect.value = "";
    renderMatches();
  });
  [courtSelect, dateInput].forEach((el) => el?.addEventListener("change", loadCreateSlots));

  // Star picker & impression chips in rate modal
  document.getElementById("rate-star-picker")?.addEventListener("click", (e) => {
    const btn = e.target.closest(".star-btn");
    if (!btn) return;
    const score = Number(btn.dataset.score);
    rateScoreInput.value = String(score);
    document.querySelectorAll("#rate-star-picker .star-btn").forEach((b) => {
      b.classList.toggle("active", Number(b.dataset.score) <= score);
    });
  });
  document.getElementById("rate-impression-chips")?.addEventListener("click", (e) => {
    const chip = e.target.closest(".impression-chip");
    if (!chip) return;
    rateImpInput.value = chip.dataset.imp;
    document.querySelectorAll("#rate-impression-chips .impression-chip").forEach((c) => {
      c.classList.toggle("active", c === chip);
    });
  });

  grid.addEventListener("click", async (e) => {
    const profBtn = e.target.closest(".view-player");
    if (profBtn) {
      openPlayerProfile(Number(profBtn.dataset.uid));
      return;
    }

    const openChat = e.target.closest(".open-chat-modal");
    if (openChat) {
      const mid = Number(openChat.dataset.id);
      chatMatchId.value = String(mid);
      chatTitle.textContent = openChat.dataset.name;
      chatBox.innerHTML = '<p class="muted">Chargement des messages…</p>';
      chatModal.classList.add("open");
      try {
        const msgs = await MatchService.getComments(mid);
        chatBox.innerHTML = msgs.length
          ? msgs.map((c) => `<div class="chat-bubble ${c.user?.id === currentUser?.id ? "mine" : ""}">
              <div class="chat-meta"><strong>${esc(c.user?.full_name || "Joueur")}</strong><span>${esc((c.created_at || "").replace("T", " "))}</span></div>
              <div style="font-size:.82rem">${esc(c.content)}</div>
            </div>`).join("")
          : '<p class="muted" style="font-size:.82rem;margin:8px">Aucun message pour l\'instant. Lancez la discussion !</p>';
        chatBox.scrollTop = chatBox.scrollHeight;
      } catch (err) {
        chatBox.innerHTML = `<p class="muted">${esc(err.message)}</p>`;
      }
      return;
    }

    const openJoin = e.target.closest(".open-join-modal");
    if (openJoin) {
      joinMatchId.value = openJoin.dataset.id;
      joinMatchTitle.textContent = openJoin.dataset.name;
      joinMatchMsg.value = "";
      joinModal.classList.add("open");
      return;
    }

    const openRate = e.target.closest(".open-rate-modal");
    if (openRate) {
      const m = [...myMatches, ...openMatches].find((x) => x.id === Number(openRate.dataset.id));
      if (!m) return;
      const toRate = m.players.filter((p) => p.id !== currentUser?.id && !m.rated_user_ids.includes(p.id));
      if (!toRate.length) return;
      rateMatchId.value = String(m.id);
      rateModalTitle.textContent = m.name;
      ratePlayerSelect.innerHTML = toRate.map((p) => `<option value="${p.id}">${esc(p.full_name)} (★ ${fmt(p.skill_rating)})</option>`).join("");
      rateCommentInput.value = "";
      rateModal.classList.add("open");
      return;
    }

    const acceptBtn = e.target.closest(".accept-req");
    const rejectBtn = e.target.closest(".reject-req");
    if (acceptBtn || rejectBtn) {
      const btn = acceptBtn || rejectBtn;
      const mid = Number(btn.dataset.mid);
      const uid = Number(btn.dataset.uid);
      btn.disabled = true;
      try {
        if (acceptBtn) {
          await MatchService.acceptRequest(mid, uid);
          toast("Joueur accepté ! Il a reçu une notification.");
        } else {
          await MatchService.rejectRequest(mid, uid);
          toast("Demande refusée.");
        }
        await loadData();
      } catch (err) {
        btn.disabled = false;
        toast(err.message, true);
      }
      return;
    }

    const leaveBtn = e.target.closest(".leave-match");
    if (leaveBtn) {
      const ok = await confirmAction({
        title: "Quitter le match",
        message: "Voulez-vous annuler votre demande ou libérer votre place ?",
        confirmLabel: "Confirmer",
        danger: true
      });
      if (!ok) return;
      leaveBtn.disabled = true;
      try {
        await MatchService.leave(Number(leaveBtn.dataset.id));
        toast("Participation annulée.");
        await loadData();
      } catch (err) {
        leaveBtn.disabled = false;
        toast(err.message, true);
      }
    }
  });

  joinForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = joinForm.querySelector("button[type=submit]");
    btn.disabled = true;
    try {
      await MatchService.join(Number(joinMatchId.value), { message: joinMatchMsg.value.trim() });
      joinModal.classList.remove("open");
      toast("Demande envoyée ! L'organisateur a été notifié.");
      await loadData();
    } catch (err) {
      toast(err.message, true);
    } finally {
      btn.disabled = false;
    }
  });

  rateForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = rateForm.querySelector("button[type=submit]");
    btn.disabled = true;
    try {
      await MatchService.rateParticipant(Number(rateMatchId.value), {
        ratee_id: Number(ratePlayerSelect.value),
        score: Number(rateScoreInput.value),
        impression: rateImpInput.value,
        comment: rateCommentInput.value.trim()
      });
      rateModal.classList.remove("open");
      toast("Évaluation enregistrée ! Le rating du joueur a été mis à jour.");
      await loadData();
    } catch (err) {
      toast(err.message, true);
    } finally {
      btn.disabled = false;
    }
  });

  chatForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const content = chatInput.value.trim();
    if (!content) return;
    const btn = chatForm.querySelector("button[type=submit]");
    btn.disabled = true;
    try {
      const c = await MatchService.addComment(Number(chatMatchId.value), content);
      chatInput.value = "";
      if (chatBox.querySelector("p.muted")) chatBox.innerHTML = "";
      chatBox.insertAdjacentHTML("beforeend", `<div class="chat-bubble mine">
        <div class="chat-meta"><strong>${esc(c.user?.full_name || "Moi")}</strong><span>${esc((c.created_at || "").replace("T", " "))}</span></div>
        <div style="font-size:.82rem">${esc(c.content)}</div>
      </div>`);
      chatBox.scrollTop = chatBox.scrollHeight;
      await loadData();
    } catch (err) {
      toast(err.message, true);
    } finally {
      btn.disabled = false;
    }
  });

  createForm?.addEventListener("submit", (e) => {
    e.preventDefault();
    const fd = new FormData(createForm);
    const courtId = Number(fd.get("court_id"));
    const court = courts.find((c) => c.id === courtId);
    const dateVal = fd.get("date");
    const timeVal = fd.get("start_time");
    if (!court || !dateVal || !timeVal) {
      toast("Veuillez sélectionner un terrain, une date et un créneau libre.", true);
      return;
    }
    const baseAmount = Number((Number(court.price_per_hour) * 1.5).toFixed(2));
    const payloadBase = {
      name: fd.get("name"),
      court_id: courtId,
      date: dateVal,
      start_time: timeVal,
      skill_level: fd.get("skill_level"),
      description: (fd.get("description") || "").toString().trim()
    };

    createForm.closest(".modal-backdrop")?.classList.remove("open");
    openCheckoutModal({
      title: "Payer & Publier le match",
      subtitle: `${court.club_name} — ${court.name} · ${fmtDate(dateVal)} à ${timeVal} (90 min)`,
      amount: baseAmount,
      confirmLabel: "Payer et publier le match",
      onConfirm: async (paymentPayload) => {
        await MatchService.create({ ...payloadBase, payment: paymentPayload });
        createForm.reset();
        if (dateInput) dateInput.value = todayStr;
        loadCreateSlots();
        toast("Paiement validé ! Match publié et terrain réservé.");
        await loadData();
      }
    });
  });

  loadData();
});
