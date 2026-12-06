window.PBUI = {
  esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  },
  fmt(n) {
    return Number(n || 0).toFixed(2).replace(/\.00$/, "");
  },
  fmtDate(d) {
    if (!d) return "—";
    return new Intl.DateTimeFormat("fr-FR", { day: "2-digit", month: "short", year: "numeric" }).format(new Date(`${d}T00:00:00`));
  },
  fmtDuration(m) {
    return m % 60 ? `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}` : `${m / 60} h`;
  },
  levelLabel(lvl) {
    return { all: "Tous niveaux", beginner: "Débutant", intermediate: "Intermédiaire", advanced: "Avancé" }[lvl] || lvl || "—";
  },
  impressionLabel(imp) {
    return {
      fair_play: "Fair-play",
      great_partner: "Super partenaire",
      competitive: "Très compétitif",
      punctual: "Ponctuel",
      learning: "En progression"
    }[imp] || imp || "Fair-play";
  },
  renderStars(score) {
    const rounded = Math.round(Number(score || 0));
    return "★".repeat(Math.max(0, Math.min(5, rounded))) + "☆".repeat(Math.max(0, 5 - rounded));
  },
  toast(message, error = false) {
    const region = document.getElementById("toast-region");
    if (!region) return;
    const el = document.createElement("div");
    el.className = `toast ${error ? "error" : ""}`;
    el.textContent = message;
    region.append(el);
    setTimeout(() => el.remove(), 4200);
  },

  confirmAction({ title = "Confirmation", message = "Confirmer cette action ?", confirmLabel = "Confirmer", danger = true } = {}) {
    return new Promise((resolve) => {
      let backdrop = document.getElementById("pb-confirm-modal");
      if (!backdrop) {
        backdrop = document.createElement("div");
        backdrop.id = "pb-confirm-modal";
        backdrop.className = "modal-backdrop";
        backdrop.innerHTML = `<div class="modal" style="max-width:410px">
          <div class="modal-head"><div><span class="eyebrow">CONFIRMATION</span><h2 id="pb-confirm-title"></h2></div>
            <button class="icon-btn" type="button" data-confirm-cancel>${window.PBIcons?.x || "✕"}</button></div>
          <p id="pb-confirm-msg" class="muted" style="margin-bottom:20px"></p>
          <div style="display:flex;justify-content:flex-end;gap:10px">
            <button class="btn btn-outline" type="button" data-confirm-cancel>Annuler</button>
            <button class="btn" type="button" id="pb-confirm-ok"></button>
          </div>
        </div>`;
        document.body.append(backdrop);
      }
      backdrop.querySelector("#pb-confirm-title").textContent = title;
      backdrop.querySelector("#pb-confirm-msg").textContent = message;
      const okBtn = backdrop.querySelector("#pb-confirm-ok");
      okBtn.textContent = confirmLabel;
      okBtn.className = `btn ${danger ? "btn-danger-outline" : "btn-primary"}`;
      backdrop.classList.add("open");

      const finish = (val) => {
        backdrop.classList.remove("open");
        backdrop.onclick = null;
        resolve(val);
      };
      backdrop.onclick = (e) => {
        if (e.target === backdrop || e.target.closest("[data-confirm-cancel]")) finish(false);
        else if (e.target === okBtn) finish(true);
      };
    });
  },

  async openPlayerProfile(userId) {
    if (!userId || !window.UserService) return;
    let backdrop = document.getElementById("pb-player-profile-modal");
    if (!backdrop) {
      backdrop = document.createElement("div");
      backdrop.id = "pb-player-profile-modal";
      backdrop.className = "modal-backdrop";
      backdrop.innerHTML = `<div class="modal" style="max-width:520px">
        <div class="modal-head"><div><span class="eyebrow">PROFIL JOUEUR</span><h2>Fiche du joueur</h2></div>
          <button class="icon-btn" type="button" data-close-profile>${window.PBIcons?.x || "✕"}</button></div>
        <div id="pb-player-profile-body"><p class="muted">Chargement du profil…</p></div>
      </div>`;
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop || e.target.closest("[data-close-profile]")) backdrop.classList.remove("open");
      });
      document.body.append(backdrop);
    }
    const body = backdrop.querySelector("#pb-player-profile-body");
    body.innerHTML = '<p class="muted">Chargement du profil…</p>';
    backdrop.classList.add("open");

    try {
      const p = await UserService.getPublicProfile(userId);
      const { esc, fmt, fmtDate, levelLabel, impressionLabel, renderStars } = window.PBUI;
      const since = p.created_at ? new Intl.DateTimeFormat("fr-FR", { month: "long", year: "numeric" }).format(new Date(p.created_at)) : "";
      const reviewsHtml = p.recent_reviews?.length
        ? p.recent_reviews.map((r) => `<div class="review-item">
            <div class="review-head">
              <strong>${esc(r.rater?.first_name || "Joueur")} · <span style="color:#E09F1F">${renderStars(r.score)}</span> (${r.score}/5)</strong>
              <span class="level-tag">${esc(impressionLabel(r.impression))}</span>
            </div>
            ${r.comment ? `<p style="font-size:.8rem;margin:4px 0;color:var(--text)">« ${esc(r.comment)} »</p>` : ""}
            <small class="muted">${esc(r.match_name || "Match")} ${r.match_date ? `· ${esc(fmtDate(r.match_date))}` : ""}</small>
          </div>`).join("")
        : '<p class="muted" style="font-size:.82rem">Aucune évaluation après match pour le moment.</p>';

      body.innerHTML = `
        <div class="profile-modal-hero">
          <div class="profile-modal-av">${esc(p.initials)}</div>
          <div style="min-width:0;flex:1">
            <h3 style="margin:0 0 3px;font-size:1.15rem">${esc(p.full_name)}</h3>
            <p class="muted" style="font-size:.78rem;margin:0 0 8px">${esc(p.city || "Ville non renseignée")}${since ? ` · Membre depuis ${esc(since)}` : ""}</p>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
              <span class="level-tag">${esc(levelLabel(p.skill_level).toUpperCase())}</span>
              <span class="rating-pill">★ ${fmt(p.skill_rating)} / 5 <small style="font-weight:500;color:#7D5A1C">(${p.rating_count} avis)</small></span>
            </div>
          </div>
        </div>
        ${p.bio ? `<p style="font-size:.84rem;color:var(--text);background:#F8FAF5;padding:10px 12px;border-radius:10px;margin-bottom:12px">${esc(p.bio)}</p>` : ""}
        <div class="profile-modal-stats">
          <div><strong>${p.stats?.matches_played ?? 0}</strong><small>Matchs joués</small></div>
          <div><strong>${fmt(p.stats?.hours_played ?? 0)} h</strong><small>Sur le court</small></div>
          <div><strong>${p.stats?.matches_organized ?? 0}</strong><small>Organisés</small></div>
        </div>
        <h4 style="margin:14px 0 8px;font-size:.86rem">Impressions & évaluations récentes</h4>
        <div style="max-height:220px;overflow:auto">${reviewsHtml}</div>`;
    } catch (err) {
      body.innerHTML = `<p class="muted">${window.PBUI.esc(err.message)}</p>`;
    }
  },

  openCheckoutModal({ title = "Paiement en ligne sécurisé", subtitle = "", amount = 0, confirmLabel = "Payer et confirmer", onConfirm }) {
    let backdrop = document.getElementById("pb-checkout-modal");
    if (!backdrop) {
      backdrop = document.createElement("div");
      backdrop.id = "pb-checkout-modal";
      backdrop.className = "modal-backdrop";
      backdrop.innerHTML = `<div class="modal" style="max-width:480px">
        <div class="modal-head"><div><span class="eyebrow">PAIEMENT EN LIGNE OBLIGATOIRE</span><h2 id="co-title"></h2></div>
          <button class="icon-btn" type="button" data-co-close>${window.PBIcons?.x || "✕"}</button></div>
        <div class="checkout-summary">
          <div id="co-subtitle" style="font-weight:700;color:var(--primary);margin-bottom:6px"></div>
          <div class="checkout-summary-row"><span>Montant initial</span><span id="co-base-amt"></span></div>
          <div class="checkout-summary-row hidden" id="co-discount-row" style="color:#278653"><span>Réduction (<span id="co-promo-lbl"></span>)</span><strong id="co-discount-amt"></strong></div>
          <div class="checkout-summary-row" style="border-top:1px solid var(--border);margin-top:6px;padding-top:6px;font-size:.95rem"><strong>Total à payer</strong><strong id="co-final-amt" style="color:var(--primary)"></strong></div>
        </div>
        <div class="checkout-card-preview">
          <div class="cc-top"><span>PADELBOOK PAY</span><span class="cc-brand" id="cc-brand-badge">VISA</span></div>
          <div class="cc-num" id="cc-num-preview">•••• •••• •••• ••••</div>
          <div class="cc-bottom"><span id="cc-holder-preview">TITULAIRE DE LA CARTE</span><span id="cc-exp-preview">MM/AA</span></div>
        </div>
        <div id="co-error" class="form-error hidden"></div>
        <form id="co-form" class="form-stack">
          <div class="promo-row">
            <input id="co-promo-input" placeholder="Code promo (ex: PADEL10, BIENVENUE)" maxlength="30">
            <button type="button" class="btn btn-outline btn-sm" id="co-apply-promo">Appliquer</button>
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center">
            <span style="font-size:.76rem;font-weight:700;color:#46534A">Carte bancaire</span>
            <button type="button" class="text-link" id="co-fill-demo" style="background:none;border:0;padding:0;font-size:.74rem">Remplir carte démo</button>
          </div>
          <label>Nom sur la carte<input id="co-holder" required placeholder="Ex. Yassine Ben Salem"></label>
          <label>Numéro de carte<input id="co-number" required inputmode="numeric" maxlength="23" placeholder="4242 4242 4242 4242"></label>
          <div class="form-row">
            <label>Expiration (MM/AA)<input id="co-expiry" required maxlength="5" placeholder="12/29"></label>
            <label>CVC<input id="co-cvc" required inputmode="numeric" maxlength="4" placeholder="123"></label>
          </div>
          <button type="submit" class="btn btn-primary btn-full" id="co-submit"></button>
          <div class="secure-note">${window.PBIcons?.lock || ""} Paiement en ligne sécurisé · Espèces non acceptées · Remboursement auto si annulation</div>
        </form>
      </div>`;
      document.body.append(backdrop);
    }

    const { fmt } = window.PBUI;
    const baseAmount = Number(amount || 0);
    let appliedPromo = "";

    const errBox = backdrop.querySelector("#co-error");
    const form = backdrop.querySelector("#co-form");
    const holderIn = backdrop.querySelector("#co-holder");
    const numIn = backdrop.querySelector("#co-number");
    const expIn = backdrop.querySelector("#co-expiry");
    const cvcIn = backdrop.querySelector("#co-cvc");
    const promoIn = backdrop.querySelector("#co-promo-input");
    const submitBtn = backdrop.querySelector("#co-submit");
    const discountRow = backdrop.querySelector("#co-discount-row");

    form.reset();
    errBox.classList.add("hidden");
    discountRow.classList.add("hidden");
    backdrop.querySelector("#co-title").textContent = title;
    backdrop.querySelector("#co-subtitle").textContent = subtitle;
    backdrop.querySelector("#co-base-amt").textContent = `${fmt(baseAmount)} TND`;
    backdrop.querySelector("#co-final-amt").textContent = `${fmt(baseAmount)} TND`;
    submitBtn.textContent = `${confirmLabel} (${fmt(baseAmount)} TND)`;
    submitBtn.disabled = false;

    const user = window.AuthService?.currentUser?.();
    if (user && !holderIn.value) holderIn.value = `${user.first_name} ${user.last_name}`.trim();

    const syncPreview = () => {
      const digits = numIn.value.replace(/\D/g, "").slice(0, 19);
      numIn.value = digits.replace(/(.{4})/g, "$1 ").trim();
      backdrop.querySelector("#cc-num-preview").textContent = numIn.value || "•••• •••• •••• ••••";
      backdrop.querySelector("#cc-holder-preview").textContent = holderIn.value.trim() || "TITULAIRE DE LA CARTE";
      backdrop.querySelector("#cc-exp-preview").textContent = expIn.value.trim() || "MM/AA";
      let brand = "CARTE";
      if (digits.startsWith("4")) brand = "VISA";
      else if (/^(5[1-5]|2[2-7])/.test(digits)) brand = "MASTERCARD";
      else if (/^3[47]/.test(digits)) brand = "AMEX";
      backdrop.querySelector("#cc-brand-badge").textContent = brand;
    };
    syncPreview();

    holderIn.oninput = syncPreview;
    numIn.oninput = syncPreview;
    expIn.oninput = () => {
      let v = expIn.value.replace(/\D/g, "").slice(0, 4);
      if (v.length >= 3) v = `${v.slice(0, 2)}/${v.slice(2)}`;
      expIn.value = v;
      syncPreview();
    };

    backdrop.querySelector("#co-fill-demo").onclick = () => {
      if (!holderIn.value.trim()) holderIn.value = "Joueur Démo";
      numIn.value = "4242424242424242";
      expIn.value = "12/29";
      cvcIn.value = "424";
      syncPreview();
    };

    backdrop.querySelector("#co-apply-promo").onclick = async () => {
      const code = promoIn.value.trim().toUpperCase();
      errBox.classList.add("hidden");
      if (!code) {
        appliedPromo = "";
        discountRow.classList.add("hidden");
        backdrop.querySelector("#co-final-amt").textContent = `${fmt(baseAmount)} TND`;
        submitBtn.textContent = `${confirmLabel} (${fmt(baseAmount)} TND)`;
        return;
      }
      try {
        const res = await PaymentService.validatePromo(code, baseAmount);
        appliedPromo = res.code;
        backdrop.querySelector("#co-promo-lbl").textContent = res.label || res.code;
        backdrop.querySelector("#co-discount-amt").textContent = `-${fmt(res.discount_amount)} TND`;
        backdrop.querySelector("#co-final-amt").textContent = `${fmt(res.final_amount)} TND`;
        submitBtn.textContent = `${confirmLabel} (${fmt(res.final_amount)} TND)`;
        discountRow.classList.remove("hidden");
        window.PBUI.toast(`Code promo ${res.code} appliqué !`);
      } catch (err) {
        appliedPromo = "";
        discountRow.classList.add("hidden");
        errBox.textContent = err.message;
        errBox.classList.remove("hidden");
      }
    };

    backdrop.onclick = (e) => {
      if (e.target === backdrop || e.target.closest("[data-co-close]")) backdrop.classList.remove("open");
    };

    form.onsubmit = async (e) => {
      e.preventDefault();
      errBox.classList.add("hidden");
      submitBtn.disabled = true;
      const prevLabel = submitBtn.textContent;
      submitBtn.textContent = "Validation du paiement...";
      try {
        await onConfirm({
          method: "online",
          card_holder: holderIn.value.trim(),
          card_number: numIn.value.replace(/\s+/g, ""),
          expiry: expIn.value.trim(),
          cvc: cvcIn.value.trim(),
          promo_code: appliedPromo || promoIn.value.trim().toUpperCase() || undefined
        });
        backdrop.classList.remove("open");
      } catch (err) {
        errBox.textContent = err.message;
        errBox.classList.remove("hidden");
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = prevLabel;
      }
    };

    backdrop.classList.add("open");
  },

  openReceiptModal(r) {
    let backdrop = document.getElementById("pb-receipt-modal");
    if (!backdrop) {
      backdrop = document.createElement("div");
      backdrop.id = "pb-receipt-modal";
      backdrop.className = "modal-backdrop";
      backdrop.innerHTML = `<div class="modal" style="max-width:440px">
        <div class="modal-head"><div><span class="eyebrow">JUSTIFICATIF EN LIGNE</span><h2>Reçu de paiement</h2></div>
          <button class="icon-btn" type="button" data-rec-close>${window.PBIcons?.x || "✕"}</button></div>
        <div id="pb-receipt-body"></div>
        <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:14px">
          <button type="button" class="btn btn-outline btn-sm" onclick="window.print()">Imprimer</button>
          <button type="button" class="btn btn-primary btn-sm" data-rec-close>Fermer</button>
        </div>
      </div>`;
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop || e.target.closest("[data-rec-close]")) backdrop.classList.remove("open");
      });
      document.body.append(backdrop);
    }
    const { esc, fmt, fmtDate } = window.PBUI;
    const p = r.payment || {};
    const statusLabel = p.status === "refunded" ? "Remboursé" : p.status === "paid" ? "Payé en ligne" : (p.status || "—");
    backdrop.querySelector("#pb-receipt-body").innerHTML = `<div class="receipt-box">
      <div class="receipt-row"><span>Référence réservation</span><strong>${esc(r.reference)}</strong></div>
      <div class="receipt-row"><span>Transaction</span><strong>${esc(p.reference || "—")} ${p.provider_reference ? `(${esc(p.provider_reference)})` : ""}</strong></div>
      <div class="receipt-row"><span>Club &amp; Terrain</span><strong>${esc(r.club.name)} · ${esc(r.court.name)}</strong></div>
      <div class="receipt-row"><span>Créneau</span><strong>${esc(fmtDate(r.date))} · ${esc(r.start_time)} – ${esc(r.end_time)}</strong></div>
      <div class="receipt-row"><span>Moyen de paiement</span><strong>${esc(p.card_brand || "Carte")} •••• ${esc(p.card_last4 || "••••")}</strong></div>
      ${p.promo_code ? `<div class="receipt-row" style="color:#278653"><span>Code promo (${esc(p.promo_code)})</span><strong>-${fmt(p.discount_amount)} TND</strong></div>` : ""}
      <div class="receipt-row"><span>Montant réglé</span><strong>${fmt(p.amount ?? r.total_price)} TND</strong></div>
      <div class="receipt-row"><span>Statut</span><strong>${esc(statusLabel)}</strong></div>
    </div>`;
    backdrop.classList.add("open");
  }
};

document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("sidebar-toggle")?.addEventListener("click", () => {
    document.getElementById("sidebar")?.classList.toggle("open");
  });

  // Modals
  document.querySelectorAll("[data-open-modal]").forEach((btn) => {
    btn.addEventListener("click", () => document.getElementById(btn.dataset.openModal)?.classList.add("open"));
  });
  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => btn.closest(".modal-backdrop")?.classList.remove("open"));
  });
  document.querySelectorAll(".modal-backdrop").forEach((bg) => {
    bg.addEventListener("click", (e) => {
      if (e.target === bg) bg.classList.remove("open");
    });
  });

  // Booking date min
  const bookingDate = document.getElementById("booking-date");
  if (bookingDate) {
    const today = new Date().toISOString().split("T")[0];
    bookingDate.setAttribute("min", today);
    if (!bookingDate.value) bookingDate.value = today;
  }
});
