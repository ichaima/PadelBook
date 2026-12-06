document.addEventListener("DOMContentLoaded", () => {
  const tbody = document.getElementById("reservation-rows");
  if (!tbody || window.PADELBOOK_CONFIG.USE_MOCK_DATA) return;
  if (!localStorage.getItem(window.PADELBOOK_CONFIG.TOKEN_KEY)) { AuthService.logout(); return; }

  const { esc, fmt, fmtDate, fmtDuration, confirmAction, openReceiptModal, toast } = window.PBUI;
  const PILL = { upcoming: ["confirmed", "Confirmée"], past: ["completed", "Terminée"], cancelled: ["cancelled", "Annulée"] };
  const paymentLabel = (p) => {
    if (!p) return "";
    const card = p.card_last4 ? ` · ${p.card_brand || "Carte"} •••• ${p.card_last4}` : "";
    if (p.status === "paid") return `Payé en ligne${card}`;
    if (p.status === "refunded") return `Remboursé${card}`;
    return "Annulé";
  };

  const matchModal = document.getElementById("open-match-from-res-modal");
  const matchForm = document.getElementById("open-match-res-form");
  const resMatchId = document.getElementById("res-match-id");
  const resMatchSummary = document.getElementById("res-match-summary");

  let reservations = [];
  let activeTab = "all";

  const handleError = (err) => {
    if (/Authentification requise|Jeton invalide|Session expirée/.test(err.message)) { AuthService.logout(); return; }
    toast(err.message, true);
  };

  const applyTab = () => {
    const rows = tbody.querySelectorAll("tr[data-status]");
    let visible = 0;
    rows.forEach((row) => {
      const show = activeTab === "all" || row.dataset.status === activeTab;
      row.hidden = !show;
      if (show) visible += 1;
    });
    const emptyRow = tbody.querySelector("tr.tab-empty-row");
    if (emptyRow) emptyRow.remove();
    if (reservations.length && visible === 0) {
      tbody.insertAdjacentHTML("beforeend", '<tr class="tab-empty-row"><td colspan="6" class="muted">Aucune réservation dans cet onglet.</td></tr>');
    }
  };

  document.querySelectorAll("[data-tabs] button").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeTab = btn.dataset.tab;
      document.querySelectorAll("[data-tabs] button").forEach((b) => b.classList.toggle("active", b === btn));
      applyTab();
    });
  });

  const render = () => {
    document.querySelectorAll("[data-tabs] button").forEach((btn) => {
      const span = btn.querySelector("span");
      const tab = btn.dataset.tab;
      if (span) span.textContent = tab === "all" ? reservations.length : reservations.filter((r) => r.phase === tab).length;
    });
    if (!reservations.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="muted">Aucune réservation pour le moment. <a class="text-link" href="courts.html">Réserver un terrain →</a></td></tr>';
      return;
    }
    tbody.innerHTML = reservations.map((r) => {
      const [pillClass, pillText] = PILL[r.phase];
      const receiptBtn = r.payment ? `<button class="btn btn-outline btn-sm view-receipt" data-id="${r.id}">Reçu</button>` : "";
      const matchAction = r.match_id
        ? `<a class="btn btn-outline btn-sm" href="matches.html?match_id=${r.match_id}">Voir match</a>`
        : (r.phase === "upcoming"
          ? `<button class="btn btn-outline btn-sm open-as-match" data-id="${r.id}">Proposer match</button>`
          : "");
      const cancelBtn = r.phase === "upcoming"
        ? `<button class="btn btn-danger-outline btn-sm cancel-reservation" data-id="${r.id}">Annuler</button>`
        : "";
      return `<tr data-status="${r.phase}">
        <td><strong>${esc(r.club.name)}</strong><small>${esc(r.court.name)} · ${esc(r.reference)}</small></td>
        <td>${fmtDate(r.date)}<small>${esc(r.start_time)} – ${esc(r.end_time)}</small></td>
        <td>${fmtDuration(r.duration_minutes)}</td>
        <td><strong>${fmt(r.total_price)} TND</strong>${r.payment?.promo_code ? `<small style="color:#278653">Promo ${esc(r.payment.promo_code)}</small>` : ""}</td>
        <td><span class="status-pill ${pillClass}">${pillText}</span>${r.payment ? `<small>${esc(paymentLabel(r.payment))}</small>` : ""}</td>
        <td><div style="display:flex;gap:6px;flex-wrap:wrap">${receiptBtn}${matchAction}${cancelBtn}</div></td></tr>`;
    }).join("");
    applyTab();
  };

  const load = async () => {
    try {
      reservations = await ReservationService.getAll();
      render();
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="6" class="muted">${esc(err.message)}</td></tr>`;
      handleError(err);
    }
  };

  tbody.addEventListener("click", async (e) => {
    const receiptBtn = e.target.closest(".view-receipt");
    if (receiptBtn) {
      const r = reservations.find((x) => x.id === Number(receiptBtn.dataset.id));
      if (r) openReceiptModal(r);
      return;
    }
    const openMatch = e.target.closest(".open-as-match");
    if (openMatch) {
      const r = reservations.find((x) => x.id === Number(openMatch.dataset.id));
      if (!r) return;
      resMatchId.value = String(r.id);
      resMatchSummary.textContent = `${r.club.name} — ${r.court.name} · ${fmtDate(r.date)} (${r.start_time} – ${r.end_time})`;
      document.getElementById("res-match-name").value = `Match à ${r.club.name}`;
      document.getElementById("res-match-desc").value = "";
      matchModal.classList.add("open");
      return;
    }
    const cancel = e.target.closest(".cancel-reservation");
    if (!cancel) return;
    const ok = await confirmAction({
      title: "Annuler & Rembourser",
      message: "Voulez-vous annuler cette réservation ? Le montant payé en ligne sera automatiquement remboursé sur votre carte.",
      confirmLabel: "Annuler et rembourser",
      danger: true
    });
    if (!ok) return;
    cancel.disabled = true;
    try {
      await ReservationService.cancel(Number(cancel.dataset.id));
      toast("Réservation annulée et remboursement en ligne effectué.");
      await load();
      window.PBRefreshNotifications?.();
    } catch (err) {
      cancel.disabled = false;
      handleError(err);
    }
  });

  matchForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = matchForm.querySelector("button[type=submit]");
    btn.disabled = true;
    try {
      await MatchService.create({
        reservation_id: Number(resMatchId.value),
        name: document.getElementById("res-match-name").value.trim(),
        skill_level: document.getElementById("res-match-level").value,
        description: document.getElementById("res-match-desc").value.trim()
      });
      matchModal.classList.remove("open");
      toast("Match ouvert publié ! Vous recevrez une notification pour chaque demande.");
      await load();
      window.PBRefreshNotifications?.();
    } catch (err) {
      handleError(err);
    } finally {
      btn.disabled = false;
    }
  });

  tbody.innerHTML = '<tr><td colspan="6" class="muted">Chargement…</td></tr>';
  load();
});
