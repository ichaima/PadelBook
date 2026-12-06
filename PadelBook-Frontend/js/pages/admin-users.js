document.addEventListener("DOMContentLoaded", () => {
  const { esc, fmt, fmtDate, confirmAction, openPlayerProfile, toast } = window.PBUI;
  const tbody = document.getElementById("users-tbody");
  const searchInput = document.getElementById("admin-search");
  const roleSelect = document.getElementById("filter-role");
  const statusSelect = document.getElementById("filter-status");
  const addForm = document.getElementById("add-user-form");
  const pager = document.getElementById("users-pager");

  let page = 1;
  const statusLabels = {
    active: ["confirmed", "Actif"],
    suspended: ["cancelled", "Suspendu"],
    pending_verification: ["pending", "À vérifier"]
  };

  const loadUsers = async () => {
    tbody.innerHTML = '<tr><td colspan="6" class="muted">Chargement…</td></tr>';
    try {
      const data = await AdminService.getUsers({
        q: searchInput?.value.trim() || "",
        role: roleSelect?.value || "",
        status: statusSelect?.value || "",
        page,
        per_page: 15
      });
      if (!data.items.length) {
        tbody.innerHTML = '<tr><td colspan="6" class="muted">Aucun utilisateur trouvé.</td></tr>';
      } else {
        tbody.innerHTML = data.items.map((u) => {
          const [pillCls, pillTxt] = statusLabels[u.status] || ["pending", u.status];
          const nextStatus = u.status === "suspended" ? "active" : "suspended";
          const toggleLabel = u.status === "suspended" ? "Réactiver" : "Suspendre";
          const isPlayer = u.role === "player";
          return `<tr>
            <td><strong>${esc(u.first_name)} ${esc(u.last_name)}</strong><small>${esc(u.email)}</small></td>
            <td>
              <span class="level-tag" style="${isPlayer ? "" : "background:var(--accent-soft);color:var(--accent)"}">${isPlayer ? "Joueur" : "Administrateur"}</span>
              ${isPlayer ? `<small>★ ${fmt(u.skill_rating ?? 3.0)} (${u.rating_count ?? 0} avis)</small>` : ""}
            </td>
            <td>${esc(fmtDate((u.created_at || "").slice(0, 10)))}</td>
            <td>${u.reservations_count ?? 0}</td>
            <td><span class="status-pill ${pillCls}">${pillTxt}</span></td>
            <td>
              <div style="display:flex;gap:6px;flex-wrap:wrap">
                ${isPlayer ? `<button class="btn btn-outline btn-sm view-player" data-id="${u.id}">Profil</button>` : ""}
                <button class="btn ${u.status === "suspended" ? "btn-outline" : "btn-danger-outline"} btn-sm toggle-status" data-id="${u.id}" data-status="${nextStatus}" data-name="${esc(u.first_name + " " + u.last_name)}">${toggleLabel}</button>
              </div>
            </td>
          </tr>`;
        }).join("");
      }
      if (pager) {
        const totalPages = Math.max(1, Math.ceil(data.total / data.per_page));
        pager.innerHTML = `<span>Page ${data.page} / ${totalPages} (${data.total} compte${data.total > 1 ? "s" : ""})</span>
          <div style="display:flex;gap:8px">
            <button class="btn btn-outline btn-sm" id="prev-page" ${data.page <= 1 ? "disabled" : ""}>← Précédent</button>
            <button class="btn btn-outline btn-sm" id="next-page" ${data.page >= totalPages ? "disabled" : ""}>Suivant →</button>
          </div>`;
      }
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="6" class="muted">${esc(err.message)}</td></tr>`;
      toast(err.message, true);
    }
  };

  [searchInput, roleSelect, statusSelect].forEach((el) => {
    el?.addEventListener("input", () => { page = 1; loadUsers(); });
    el?.addEventListener("change", () => { page = 1; loadUsers(); });
  });

  pager?.addEventListener("click", (e) => {
    if (e.target.id === "prev-page" && page > 1) { page -= 1; loadUsers(); }
    if (e.target.id === "next-page") { page += 1; loadUsers(); }
  });

  tbody.addEventListener("click", async (e) => {
    const profBtn = e.target.closest(".view-player");
    if (profBtn) {
      openPlayerProfile(Number(profBtn.dataset.id));
      return;
    }
    const statusBtn = e.target.closest(".toggle-status");
    if (!statusBtn) return;
    const suspending = statusBtn.dataset.status === "suspended";
    const ok = await confirmAction({
      title: suspending ? "Suspendre le compte" : "Réactiver le compte",
      message: `${suspending ? "Suspendre" : "Réactiver"} l'accès de ${statusBtn.dataset.name} ?`,
      confirmLabel: suspending ? "Suspendre" : "Réactiver",
      danger: suspending
    });
    if (!ok) return;
    statusBtn.disabled = true;
    try {
      await AdminService.updateUser(Number(statusBtn.dataset.id), { status: statusBtn.dataset.status });
      toast("Statut du compte mis à jour.");
      await loadUsers();
    } catch (err) {
      statusBtn.disabled = false;
      toast(err.message, true);
    }
  });

  addForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = addForm.querySelector("button[type=submit]");
    btn.disabled = true;
    const fd = new FormData(addForm);
    const payload = {
      full_name: fd.get("full_name"),
      email: fd.get("email"),
      role: fd.get("role")
    };
    if (fd.get("password")) payload.password = fd.get("password");
    try {
      const created = await AdminService.createUser(payload);
      addForm.closest(".modal-backdrop")?.classList.remove("open");
      addForm.reset();
      if (created.temporary_password) {
        toast(`Compte créé. Mot de passe temporaire : ${created.temporary_password}`);
      } else {
        toast("Compte créé avec succès.");
      }
      page = 1;
      await loadUsers();
    } catch (err) {
      toast(err.message, true);
    } finally {
      btn.disabled = false;
    }
  });

  loadUsers();
});
