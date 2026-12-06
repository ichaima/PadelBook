document.addEventListener("DOMContentLoaded", async () => {
  const grid = document.getElementById("court-grid");
  if (!grid || window.PADELBOOK_CONFIG.USE_MOCK_DATA) return;
  if (!localStorage.getItem(window.PADELBOOK_CONFIG.TOKEN_KEY)) { AuthService.logout(); return; }

  const { esc, fmt, toast } = window.PBUI;
  const ico = window.PBIcons || {};
  const FAV_KEY = "padelbook_favorite_clubs";
  const normalize = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();

  const getFavs = () => {
    try { return new Set(JSON.parse(localStorage.getItem(FAV_KEY) || "[]")); }
    catch { return new Set(); }
  };
  const saveFavs = (set) => localStorage.setItem(FAV_KEY, JSON.stringify([...set]));

  const searchInput = document.getElementById("court-search");
  const zoneSelect = document.getElementById("court-location");
  const surfaceSelect = document.getElementById("court-surface");
  const sortSelect = document.getElementById("court-sort");
  const clearBtn = document.getElementById("clear-filters");
  const chipsContainer = document.getElementById("court-quick-chips");
  const countEl = document.querySelector(".results-count");

  let allClubs = [];
  let quickFilter = "all"; // all | fav | budget | top

  const card = (c, i) => {
    const favs = getFavs();
    const isFav = favs.has(c.id);
    const surfaces = [...new Set((c.courts || []).filter((k) => k.status === "active").map((k) => k.surface))];
    const amenitiesHtml = (c.amenities || []).slice(0, 3).map((a) => `<span>${esc(a)}</span>`).join("");
    const surfacePills = surfaces.map((s) => `<span class="surface-pill">${s === "indoor" ? "Indoor" : "Outdoor"}</span>`).join("");
    const ratingBadge = c.average_rating
      ? `<span class="rating">${ico.star || "★"} ${fmt(c.average_rating)} <small style="color:var(--muted);font-weight:500">(${c.reviews_count})</small></span>`
      : `<span class="rating" style="color:var(--muted);font-weight:600">Nouveau</span>`;
    return `
      <article class="court-card" data-id="${c.id}" data-order="${i}"
               data-search="${esc(normalize([c.name, c.location, c.address, ...(c.amenities || [])].filter(Boolean).join(" ")))}"
               data-location="${esc(c.location)}" data-price="${Number(c.price_from || 0)}"
               data-rating="${Number(c.average_rating || 0)}"
               data-courts="${Number(c.active_courts_count || 0)}" data-surfaces="${esc(surfaces.join(","))}">
        <div class="court-image court-img-${(i % 4) + 1}">
          ${i === 0 ? '<span class="tag tag-dark">POPULAIRE</span>' : (Number(c.price_from) <= 38 ? '<span class="tag">BON PRIX</span>' : "")}
          <button type="button" class="favorite-btn ${isFav ? "active" : ""}" data-fav-id="${c.id}" aria-label="Ajouter aux favoris">${ico.heart || "♡"}</button>
          ${surfacePills ? `<div class="court-surface-pills">${surfacePills}</div>` : ""}
        </div>
        <div class="court-card-body">
          <div class="court-title"><div><h3>${esc(c.name)}</h3>
            <p>${ico.mapPin || ""} ${esc(c.address ? `${c.address}, ${c.location}` : c.location)}</p></div>${ratingBadge}</div>
          ${amenitiesHtml ? `<div class="amenities-mini">${amenitiesHtml}</div>` : ""}
          <div class="court-meta">
            <span>${ico.grid || ""} ${c.active_courts_count} terrain${c.active_courts_count > 1 ? "s" : ""}</span>
            <span>${ico.clock || ""} ${esc(c.opens_at)} – ${esc(c.closes_at)}</span>
          </div>
          <div class="court-card-bottom">
            <div><strong>${fmt(c.price_from)} TND</strong><small> / heure</small></div>
            <a class="btn btn-primary btn-sm" href="court-details.html?club_id=${c.id}">Voir &amp; réserver</a>
          </div>
        </div>
      </article>`;
  };

  const applyFilters = () => {
    const cards = [...grid.querySelectorAll(".court-card")];
    if (!allClubs.length) return;
    const q = normalize(searchInput?.value);
    const loc = zoneSelect?.value || "";
    const surf = surfaceSelect?.value || "";
    const favs = getFavs();
    let visible = 0;

    cards.forEach((c) => {
      const surfaces = (c.dataset.surfaces || "").split(",").filter(Boolean);
      const id = Number(c.dataset.id);
      const price = Number(c.dataset.price || 0);
      const rating = Number(c.dataset.rating || 0);
      const matchSearch = !q || (c.dataset.search || "").includes(q);
      const matchLoc = !loc || c.dataset.location === loc;
      const matchSurf = !surf || surfaces.includes(surf);
      const matchQuick =
        quickFilter === "all" ||
        (quickFilter === "fav" && favs.has(id)) ||
        (quickFilter === "budget" && price <= 38) ||
        (quickFilter === "top" && rating >= 4);
      const ok = matchSearch && matchLoc && matchSurf && matchQuick;
      c.hidden = !ok;
      if (ok) visible += 1;
    });

    const sortBy = sortSelect?.value || "recommended";
    if (sortBy === "price") {
      cards.sort((a, b) => +a.dataset.price - +b.dataset.price).forEach((c) => grid.append(c));
    } else if (sortBy === "price_desc") {
      cards.sort((a, b) => +b.dataset.price - +a.dataset.price).forEach((c) => grid.append(c));
    } else if (sortBy === "rating") {
      cards.sort((a, b) => +b.dataset.rating - +a.dataset.rating).forEach((c) => grid.append(c));
    } else if (sortBy === "courts") {
      cards.sort((a, b) => +b.dataset.courts - +a.dataset.courts).forEach((c) => grid.append(c));
    } else {
      cards.sort((a, b) => +a.dataset.order - +b.dataset.order).forEach((c) => grid.append(c));
    }

    if (countEl) {
      countEl.textContent = `${String(visible).padStart(2, "0")} club${visible > 1 ? "s" : ""} disponible${visible > 1 ? "s" : ""}`;
    }

    let empty = grid.querySelector(".filter-empty-state");
    if (visible === 0) {
      if (!empty) {
        empty = document.createElement("div");
        empty.className = "panel empty-state filter-empty-state";
        empty.style.gridColumn = "1 / -1";
        empty.innerHTML = `<strong>Aucun club ne correspond à vos filtres</strong>
          <p class="muted" style="margin-bottom:14px">Essayez une autre zone, surface ou réinitialisez les filtres.</p>
          <button type="button" class="btn btn-outline btn-sm" id="inline-reset-filters">Réinitialiser les filtres</button>`;
        grid.append(empty);
        empty.querySelector("#inline-reset-filters")?.addEventListener("click", resetFilters);
      }
      empty.hidden = false;
    } else if (empty) {
      empty.hidden = true;
    }
  };

  const resetFilters = () => {
    if (searchInput) searchInput.value = "";
    if (zoneSelect) zoneSelect.value = "";
    if (surfaceSelect) surfaceSelect.value = "";
    if (sortSelect) sortSelect.value = "recommended";
    quickFilter = "all";
    chipsContainer?.querySelectorAll("[data-qfilter]").forEach((b) => {
      b.classList.toggle("active", b.dataset.qfilter === "all");
    });
    applyFilters();
  };

  [searchInput, zoneSelect, surfaceSelect, sortSelect].forEach((el) => {
    el?.addEventListener("input", applyFilters);
    el?.addEventListener("change", applyFilters);
  });
  clearBtn?.addEventListener("click", resetFilters);

  chipsContainer?.addEventListener("click", (e) => {
    const qBtn = e.target.closest("[data-qfilter]");
    if (qBtn) {
      quickFilter = qBtn.dataset.qfilter;
      chipsContainer.querySelectorAll("[data-qfilter]").forEach((b) => b.classList.toggle("active", b === qBtn));
      applyFilters();
      return;
    }
    const sBtn = e.target.closest("[data-sfilter]");
    if (sBtn && surfaceSelect) {
      const val = sBtn.dataset.sfilter;
      surfaceSelect.value = surfaceSelect.value === val ? "" : val;
      chipsContainer.querySelectorAll("[data-sfilter]").forEach((b) => {
        b.classList.toggle("active", b.dataset.sfilter === surfaceSelect.value);
      });
      applyFilters();
    }
  });

  surfaceSelect?.addEventListener("change", () => {
    chipsContainer?.querySelectorAll("[data-sfilter]").forEach((b) => {
      b.classList.toggle("active", b.dataset.sfilter === surfaceSelect.value);
    });
  });

  grid.innerHTML = '<p class="muted">Chargement des clubs…</p>';
  try {
    allClubs = await Api.get("/clubs");
    const zones = [...new Set(allClubs.map((c) => c.location))].sort();
    if (zoneSelect) {
      zoneSelect.innerHTML = '<option value="">Toutes les zones</option>' + zones.map((z) => `<option value="${esc(z)}">${esc(z)}</option>`).join("");
    }
    grid.innerHTML = allClubs.length ? allClubs.map(card).join("") : '<p class="muted">Aucun club disponible pour le moment.</p>';
    applyFilters();
  } catch (err) {
    if (/Authentification requise|Jeton invalide|Session expirée/.test(err.message)) { AuthService.logout(); return; }
    grid.innerHTML = `<p class="muted">${esc(err.message)}</p>`;
  }

  grid.addEventListener("click", (e) => {
    const btn = e.target.closest(".favorite-btn");
    if (!btn) return;
    const id = Number(btn.dataset.favId);
    const favs = getFavs();
    if (favs.has(id)) {
      favs.delete(id);
      btn.classList.remove("active");
      toast("Retiré des favoris.");
    } else {
      favs.add(id);
      btn.classList.add("active");
      toast("Club ajouté aux favoris !");
    }
    saveFavs(favs);
    if (quickFilter === "fav") applyFilters();
  });
});
