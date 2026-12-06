document.addEventListener("DOMContentLoaded", () => {
  const { esc, fmt, toast } = window.PBUI;
  const tbody = document.getElementById("courts-tbody");
  const searchInput = document.getElementById("admin-search");
  const statusSelect = document.getElementById("filter-status");
  const addForm = document.getElementById("add-court-form");
  const editModal = document.getElementById("edit-court");
  const editForm = document.getElementById("edit-court-form");
  const statEls = document.querySelectorAll(".compact-stats .stat-card strong");

  let courts = [];

  const render = () => {
    const q = (searchInput?.value || "").trim().toLowerCase();
    const st = statusSelect?.value || "";
    const filtered = courts.filter((c) => {
      const matchQ = !q || c.club_name.toLowerCase().includes(q) || c.name.toLowerCase().includes(q) || c.location.toLowerCase().includes(q);
      const matchSt = !st || c.status === st;
      return matchQ && matchSt;
    });

    if (!filtered.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="muted">Aucun terrain trouvé.</td></tr>';
      return;
    }

    tbody.innerHTML = filtered.map((c) => {
      const active = c.status === "active";
      const nextStatus = active ? "maintenance" : "active";
      return `<tr>
        <td><strong>${esc(c.club_name)} — ${esc(c.name)}</strong><small>${c.surface === "indoor" ? "Indoor" : "Outdoor"}</small></td>
        <td>${esc(c.location)}</td>
        <td><strong>${fmt(c.price_per_hour)} TND</strong></td>
        <td>#${c.club_id}</td>
        <td><span class="status-pill ${active ? "confirmed" : "pending"}">${active ? "Actif" : "Maintenance"}</span></td>
        <td>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            <button class="btn btn-outline btn-sm edit-court" data-id="${c.id}">Modifier</button>
            <button class="btn btn-outline btn-sm toggle-court" data-id="${c.id}" data-status="${nextStatus}">${active ? "Maintenance" : "Activer"}</button>
          </div>
        </td>
      </tr>`;
    }).join("");
  };

  const loadCourts = async () => {
    tbody.innerHTML = '<tr><td colspan="6" class="muted">Chargement…</td></tr>';
    try {
      courts = await AdminService.getCourts();
      const activeCount = courts.filter((c) => c.status === "active").length;
      if (statEls[0]) statEls[0].textContent = String(courts.length).padStart(2, "0");
      if (statEls[1]) statEls[1].textContent = String(activeCount).padStart(2, "0");
      if (statEls[2]) statEls[2].textContent = String(courts.length - activeCount).padStart(2, "0");
      render();
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="6" class="muted">${esc(err.message)}</td></tr>`;
      toast(err.message, true);
    }
  };

  [searchInput, statusSelect].forEach((el) => {
    el?.addEventListener("input", render);
    el?.addEventListener("change", render);
  });

  tbody.addEventListener("click", async (e) => {
    const editBtn = e.target.closest(".edit-court");
    if (editBtn) {
      const c = courts.find((x) => x.id === Number(editBtn.dataset.id));
      if (!c) return;
      document.getElementById("edit-court-id").value = String(c.id);
      document.getElementById("edit-court-name").value = c.name;
      document.getElementById("edit-court-price").value = c.price_per_hour;
      document.getElementById("edit-court-surface").value = c.surface;
      document.getElementById("edit-court-status").value = c.status;
      editModal.classList.add("open");
      return;
    }

    const btn = e.target.closest(".toggle-court");
    if (!btn) return;
    btn.disabled = true;
    try {
      await AdminService.updateCourt(Number(btn.dataset.id), { status: btn.dataset.status });
      toast("Statut du terrain mis à jour.");
      await loadCourts();
    } catch (err) {
      btn.disabled = false;
      toast(err.message, true);
    }
  });

  editForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = editForm.querySelector("button[type=submit]");
    btn.disabled = true;
    try {
      await AdminService.updateCourt(Number(document.getElementById("edit-court-id").value), {
        name: document.getElementById("edit-court-name").value.trim(),
        price_per_hour: Number(document.getElementById("edit-court-price").value),
        surface: document.getElementById("edit-court-surface").value,
        status: document.getElementById("edit-court-status").value
      });
      editModal.classList.remove("open");
      toast("Terrain mis à jour avec succès.");
      await loadCourts();
    } catch (err) {
      toast(err.message, true);
    } finally {
      btn.disabled = false;
    }
  });

  addForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = addForm.querySelector("button[type=submit]");
    btn.disabled = true;
    const fd = new FormData(addForm);
    const payload = {
      club_name: fd.get("club_name"),
      location: fd.get("location"),
      price_per_hour: Number(fd.get("price_per_hour")),
      surface: fd.get("surface")
    };
    if (fd.get("name")) payload.name = fd.get("name");
    try {
      await AdminService.createCourt(payload);
      addForm.closest(".modal-backdrop")?.classList.remove("open");
      addForm.reset();
      toast("Terrain enregistré avec succès.");
      await loadCourts();
    } catch (err) {
      toast(err.message, true);
    } finally {
      btn.disabled = false;
    }
  });

  loadCourts();
});
