document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("booking-form");
  if (!form || window.PADELBOOK_CONFIG.USE_MOCK_DATA) return;
  if (!localStorage.getItem(window.PADELBOOK_CONFIG.TOKEN_KEY)) { AuthService.logout(); return; }

  const { esc, fmt, fmtDate, renderStars, openCheckoutModal, toast } = window.PBUI;
  const dateInput = document.getElementById("booking-date");
  const timeSelect = document.getElementById("booking-time");
  const slotPills = document.getElementById("slot-pills");
  const durationSelect = document.getElementById("booking-duration");
  const totalEl = document.getElementById("booking-total");
  const priceBig = document.querySelector(".booking-price-big");
  const openMatchCb = document.getElementById("open-as-match-cb");
  const openMatchFields = document.getElementById("open-match-fields");
  const matchNameInput = document.getElementById("booking-match-name");
  const matchLevelSelect = document.getElementById("booking-match-level");
  const ratingBadge = document.getElementById("club-rating-badge");
  const reviewsList = document.getElementById("club-reviews-list");
  const reviewsCount = document.getElementById("club-reviews-count");
  const reviewForm = document.getElementById("club-review-form");
  const submitBtn = form.querySelector("button[type=submit]");

  const handleError = (err) => {
    if (/Authentification requise|Jeton invalide|Session expirée/.test(err.message)) { AuthService.logout(); return; }
    toast(err.message, true);
  };

  let club = null;
  let loadSeq = 0;

  const minutes = () => Math.round(Number(durationSelect.value) * 60);
  const selectedCourt = () => {
    const radio = document.querySelector('input[name="court"]:checked');
    return club && radio ? club.courts.find((c) => c.id === Number(radio.value)) : null;
  };
  const currentTotal = () => {
    const court = selectedCourt();
    return court ? Number((court.price_per_hour * minutes() / 60).toFixed(2)) : 0;
  };

  const updatePrice = () => {
    const court = selectedCourt();
    if (!court) return;
    if (priceBig && priceBig.firstChild) priceBig.firstChild.textContent = `${fmt(court.price_per_hour)} TND `;
    totalEl.textContent = `${fmt(currentTotal())} TND`;
  };

  const syncSlotPills = () => {
    if (!slotPills) return;
    slotPills.querySelectorAll(".slot-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.time === timeSelect.value);
    });
  };

  const setOptions = (placeholder, slots, keep) => {
    timeSelect.innerHTML = "";
    timeSelect.append(new Option(placeholder, ""));
    slots.forEach((s) => timeSelect.append(new Option(`${s.start_time} → ${s.end_time}`, s.start_time)));
    if (keep && slots.some((s) => s.start_time === keep)) timeSelect.value = keep;
    else if (slots.length) timeSelect.value = slots[0].start_time;

    if (slotPills) {
      if (!slots.length) {
        slotPills.innerHTML = `<p class="muted" style="grid-column:1/-1;font-size:.78rem">${esc(placeholder)}</p>`;
      } else {
        slotPills.innerHTML = slots.map((s) =>
          `<button type="button" class="slot-pill ${s.start_time === timeSelect.value ? "active" : ""}" data-time="${s.start_time}" title="${s.start_time} → ${s.end_time}">${s.start_time}</button>`
        ).join("");
      }
    }
  };

  const loadSlots = async () => {
    updatePrice();
    const court = selectedCourt();
    if (!court || !dateInput.value) { setOptions("Choisir un horaire", []); return; }
    const seq = ++loadSeq;
    const keep = timeSelect.value;
    try {
      const data = await Api.get(`/courts/${court.id}/availability?date=${dateInput.value}&duration_minutes=${minutes()}`);
      if (seq !== loadSeq) return;
      const free = data.slots.filter((s) => s.available);
      setOptions(free.length ? "Choisir un horaire" : "Aucun créneau disponible", free, keep);
    } catch (err) {
      if (seq === loadSeq) handleError(err);
    }
  };

  const renderReviews = () => {
    if (!club) return;
    if (ratingBadge) {
      if (club.average_rating) {
        ratingBadge.innerHTML = `★ ${fmt(club.average_rating)} <small>(${club.reviews_count} avis)</small>`;
        ratingBadge.hidden = false;
      } else {
        ratingBadge.innerHTML = `Nouveau <small>(0 avis)</small>`;
        ratingBadge.hidden = false;
      }
    }
    if (reviewsCount) reviewsCount.textContent = `${club.reviews_count || 0} avis`;
    if (reviewsList) {
      const items = club.reviews || [];
      reviewsList.innerHTML = items.length
        ? items.map((rv) => `<div class="review-item">
            <div class="review-head">
              <strong>${esc(rv.user?.full_name || "Joueur")}</strong>
              <span style="color:#E09F1F;font-weight:700">${renderStars(rv.score)} (${rv.score}/5)</span>
            </div>
            ${rv.comment ? `<p style="font-size:.82rem;margin:4px 0;color:var(--text)">« ${esc(rv.comment)} »</p>` : ""}
            <small class="muted">${esc(fmtDate((rv.created_at || "").slice(0, 10)))}</small>
          </div>`).join("")
        : '<p class="muted" style="font-size:.83rem">Aucun avis pour le moment. Soyez le premier après votre réservation !</p>';
    }
  };

  slotPills?.addEventListener("click", (e) => {
    const pill = e.target.closest(".slot-pill");
    if (!pill) return;
    timeSelect.value = pill.dataset.time;
    syncSlotPills();
  });
  timeSelect?.addEventListener("change", syncSlotPills);

  openMatchCb?.addEventListener("change", () => {
    const checked = openMatchCb.checked;
    openMatchFields?.classList.toggle("hidden", !checked);
    if (matchNameInput) matchNameInput.required = checked;
    if (checked && durationSelect.value !== "1.5") {
      durationSelect.value = "1.5";
      loadSlots();
    }
    durationSelect.disabled = checked;
    if (checked && club && !matchNameInput.value) {
      matchNameInput.value = `Match à ${club.name}`;
    }
  });

  const fillPage = () => {
    const title = document.querySelector(".detail-title h1");
    if (title) {
      const words = club.name.split(" ");
      title.textContent = words.length > 1 ? words.slice(0, -1).join(" ") + " " : club.name;
      if (words.length > 1) { const em = document.createElement("em"); em.textContent = words[words.length - 1]; title.append(em); }
    }
    const eyebrow = document.querySelector(".detail-title .eyebrow");
    if (eyebrow) eyebrow.textContent = [club.location, club.address].filter(Boolean).join(" · ").toUpperCase();
    const subtitle = document.querySelector(".detail-title p.muted");
    if (subtitle) subtitle.textContent = `Ouvert de ${club.opens_at} à ${club.closes_at}`;
    const amenities = document.querySelector(".amenities");
    if (amenities) {
      amenities.innerHTML = club.amenities.map((a) => `<span>${window.PBIcons?.check || "✓"} ${esc(a)}</span>`).join("");
      amenities.hidden = !club.amenities.length;
    }
    const about = document.querySelector(".panel p.muted");
    if (about) about.textContent = club.description || `Club situé à ${club.location}. Réservez votre terrain en quelques clics.`;

    const choice = document.querySelector(".court-choice");
    if (choice) {
      const firstActive = club.courts.find((c) => c.status === "active");
      choice.innerHTML = club.courts.map((c) => `
        <label><input type="radio" name="court" value="${c.id}" ${c === firstActive ? "checked" : ""} ${c.status !== "active" ? "disabled" : ""}>
          ${esc(c.name)} <small>${c.surface === "indoor" ? "Indoor" : "Outdoor"} · ${fmt(c.price_per_hour)} TND/h${c.status !== "active" ? " · maintenance" : ""}</small></label>`).join("");
      choice.querySelectorAll('input[name="court"]').forEach((r) => r.addEventListener("change", loadSlots));
    }
    renderReviews();
  };

  const init = async () => {
    try {
      const params = new URLSearchParams(location.search);
      let clubId = params.get("club_id");
      if (!clubId) {
        const clubs = await CourtService.getClubs();
        clubId = clubs[0]?.id;
      }
      if (!clubId) { toast("Aucun club disponible.", true); submitBtn.disabled = true; return; }
      club = await CourtService.getClub(clubId);
      fillPage();
      updatePrice();
      loadSlots();
    } catch (err) {
      handleError(err);
    }
  };

  [dateInput, durationSelect].forEach((el) => el.addEventListener("change", loadSlots));

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    e.stopImmediatePropagation();
    const court = selectedCourt();
    if (!court) { toast("Aucun terrain disponible.", true); return; }
    if (!dateInput.value || !timeSelect.value) { toast("Veuillez choisir une date et un horaire.", true); return; }
    if (openMatchCb?.checked && !matchNameInput.value.trim()) { toast("Veuillez saisir un nom pour le match.", true); return; }

    openCheckoutModal({
      title: openMatchCb?.checked ? "Payer & Publier le match" : "Payer & Confirmer la réservation",
      subtitle: `${club.name} — ${court.name} · ${fmtDate(dateInput.value)} à ${timeSelect.value} (${minutes()} min)`,
      amount: currentTotal(),
      confirmLabel: openMatchCb?.checked ? "Payer et publier le match" : "Payer et réserver",
      onConfirm: async (paymentPayload) => {
        if (openMatchCb?.checked) {
          const m = await MatchService.create({
            name: matchNameInput.value.trim(),
            court_id: court.id,
            date: dateInput.value,
            start_time: timeSelect.value,
            skill_level: matchLevelSelect.value,
            payment: paymentPayload
          });
          toast(`Paiement validé ! Match « ${m.name} » publié.`);
          openMatchCb.checked = false;
          openMatchCb.dispatchEvent(new Event("change"));
        } else {
          const r = await ReservationService.create({
            court_id: court.id,
            date: dateInput.value,
            start_time: timeSelect.value,
            duration_minutes: minutes(),
            payment: paymentPayload
          });
          toast(`Réservation ${r.reference} payée et confirmée (${fmt(r.total_price)} TND) !`);
        }
        window.PBRefreshNotifications?.();
        await loadSlots();
      }
    });
  }, true);

  reviewForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!club) return;
    const btn = reviewForm.querySelector("button[type=submit]");
    btn.disabled = true;
    try {
      club = await CourtService.addReview(club.id, {
        score: Number(document.getElementById("club-review-score").value),
        comment: document.getElementById("club-review-comment").value.trim()
      });
      document.getElementById("club-review-comment").value = "";
      renderReviews();
      toast("Merci pour votre avis !");
    } catch (err) {
      handleError(err);
    } finally {
      btn.disabled = false;
    }
  });

  init();
});
