document.addEventListener("DOMContentLoaded", async () => {
  const { esc, fmt, fmtDate, impressionLabel, renderStars, toast } = window.PBUI;
  const form = document.getElementById("profile-form");
  const saveBtn = document.getElementById("save-profile");
  const pwdForm = document.getElementById("password-form");
  const reviewsList = document.getElementById("profile-reviews-list");
  const ratingPill = document.getElementById("profile-rating-pill");

  const levelLabels = { beginner: "DÉBUTANT", intermediate: "INTERMÉDIAIRE", advanced: "AVANCÉ" };

  const fillProfile = (u) => {
    const initials = `${(u.first_name || "U")[0]}${(u.last_name || "")[0] || ""}`.toUpperCase();
    const card = document.querySelector(".profile-card");
    if (card) {
      card.querySelector(".profile-avatar").textContent = initials;
      card.querySelector("h2").textContent = `${u.first_name} ${u.last_name}`.trim();
      const created = u.created_at ? new Intl.DateTimeFormat("fr-FR", { month: "long", year: "numeric" }).format(new Date(u.created_at)) : "";
      card.querySelector("p.muted").textContent = created ? `Membre depuis ${created}` : "";
      const roleLabel = u.role === "admin" ? "ADMINISTRATEUR" : `JOUEUR · ${levelLabels[u.skill_level] || "INTERMÉDIAIRE"}`;
      card.querySelector(".level-tag").textContent = roleLabel;
      if (ratingPill) {
        ratingPill.innerHTML = `<span class="rating-pill">★ ${fmt(u.skill_rating ?? 3.0)} / 5 · ${u.rating_count ?? 0} avis</span>`;
      }
      const statsEls = card.querySelectorAll(".profile-stats strong");
      if (u.stats && statsEls.length >= 3) {
        statsEls[0].textContent = String(u.stats.matches_played ?? 0);
        statsEls[1].textContent = `${fmt(u.stats.hours_played ?? 0)} h`;
        statsEls[2].textContent = `${fmt(u.skill_rating ?? 3.0)} ★`;
      } else if (statsEls.length >= 3) {
        statsEls[0].textContent = "—";
        statsEls[1].textContent = "—";
        statsEls[2].textContent = `${fmt(u.skill_rating ?? 3.0)} ★`;
      }
    }

    if (reviewsList) {
      if (u.recent_reviews?.length) {
        reviewsList.innerHTML = u.recent_reviews.map((r) => `<div class="review-item">
          <div class="review-head">
            <strong>${esc(r.rater?.first_name || "Joueur")} · <span style="color:#E09F1F">${renderStars(r.score)}</span> (${r.score}/5)</strong>
            <span class="level-tag">${esc(impressionLabel(r.impression))}</span>
          </div>
          ${r.comment ? `<p style="font-size:.82rem;margin:4px 0;color:var(--text)">« ${esc(r.comment)} »</p>` : ""}
          <small class="muted">${esc(r.match_name || "Match")} ${r.match_date ? `· ${esc(fmtDate(r.match_date))}` : ""}</small>
        </div>`).join("");
      } else {
        reviewsList.innerHTML = '<p class="muted" style="font-size:.84rem">Aucune évaluation reçue pour le moment. Jouez des matchs pour accumuler votre rating !</p>';
      }
    }

    if (form) {
      form.first_name.value = u.first_name || "";
      form.last_name.value = u.last_name || "";
      form.email.value = u.email || "";
      form.phone.value = u.phone || "";
      form.city.value = u.city || "";
      form.bio.value = u.bio || "";
      form.skill_level.value = u.skill_level || "intermediate";
    }
  };

  try {
    const me = await UserService.getMe();
    fillProfile(me);
  } catch (err) {
    toast(err.message, true);
  }

  const submitProfile = async () => {
    if (!form || !form.reportValidity()) return;
    saveBtn.disabled = true;
    const label = saveBtn.textContent;
    saveBtn.textContent = "Enregistrement...";
    try {
      const updated = await UserService.updateMe({
        first_name: form.first_name.value.trim(),
        last_name: form.last_name.value.trim(),
        email: form.email.value.trim(),
        phone: form.phone.value.trim(),
        city: form.city.value.trim(),
        bio: form.bio.value.trim(),
        skill_level: form.skill_level.value
      });
      localStorage.setItem(window.PADELBOOK_CONFIG.USER_KEY, JSON.stringify(updated));
      fillProfile(updated);
      const topName = document.querySelector(".topbar-user strong");
      const topAvatar = document.querySelector(".topbar-user .user-avatar");
      if (topName) topName.textContent = `${updated.first_name} ${updated.last_name}`.trim();
      if (topAvatar) topAvatar.textContent = `${updated.first_name[0]}${updated.last_name[0]}`.toUpperCase();
      toast("Profil mis à jour avec succès.");
    } catch (err) {
      toast(err.message, true);
    } finally {
      saveBtn.disabled = false;
      saveBtn.textContent = label;
    }
  };

  saveBtn?.addEventListener("click", submitProfile);
  form?.addEventListener("submit", (e) => { e.preventDefault(); submitProfile(); });

  pwdForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const cur = pwdForm.current_password.value;
    const nxt = pwdForm.new_password.value;
    const confirm = pwdForm.confirm_password.value;
    if (nxt !== confirm) {
      toast("Les nouveaux mots de passe ne correspondent pas.", true);
      return;
    }
    const btn = pwdForm.querySelector("button[type=submit]");
    btn.disabled = true;
    try {
      await UserService.changePassword({ current_password: cur, new_password: nxt });
      pwdForm.reset();
      toast("Mot de passe modifié avec succès.");
    } catch (err) {
      toast(err.message, true);
    } finally {
      btn.disabled = false;
    }
  });
});
