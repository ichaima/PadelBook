document.addEventListener("DOMContentLoaded", () => {
  const { esc, fmt, fmtDate, confirmAction, toast } = window.PBUI;
  const tbody = document.getElementById("reservations-tbody");
  const searchInput = document.getElementById("admin-search");
  const statusSelect = document.getElementById("filter-status");
  const dateInput = document.getElementById("filter-date");
  const exportBtn = document.getElementById("export-reservations");
  const pager = document.getElementById("reservations-pager");
  const statEls = document.querySelectorAll(".compact-stats .stat-card strong");

  let page = 1;

  const currentFilters = () => ({
    q: searchInput?.value.trim() || "",
    status: statusSelect?.value || "",
    date: dateInput?.value || ""
  });

  const loadSummary = async () => {
    try {
      const s = await AdminService.getStats(30);
      if (statEls[0]) statEls[0].textContent = String(s.reservations.total_this_month ?? s.reservations.this_month);
      if (statEls[1]) statEls[1].textContent = String(s.reservations.confirmed_this_month ?? s.reservations.this_month);
      if (statEls[2]) statEls[2].textContent = String(s.reservations.pending_payments ?? 0);
      if (statEls[3]) statEls[3].textContent = String(s.reservations.cancelled_this_month ?? 0);
    } catch { /* ignore */ }
  };

  const loadReservations = async () => {
    tbody.innerHTML = '<tr><td colspan="7" class="muted">Chargement…</td></tr>';
    try {
      const data = await AdminService.getReservations({ ...currentFilters(), page, per_page: 15 });
      if (!data.items.length) {
        tbody.innerHTML = '<tr><td colspan="7" class="muted">Aucune réservation trouvée.</td></tr>';
      } else {
        tbody.innerHTML = data.items.map((r) => {
          const confirmed = r.status === "confirmed";
          return `<tr>
            <td><strong>#${esc(r.reference)}</strong></td>
            <td><strong>${esc(r.user?.name || "—")}</strong><small>${esc(r.user?.email || "")}</small></td>
            <td>${esc(r.club.name)} · ${esc(r.court.name)}</td>
            <td>${esc(fmtDate(r.date))} · ${esc(r.start_time)}</td>
            <td>${fmt(r.total_price)} TND</td>
            <td><span class="status-pill ${confirmed ? "confirmed" : "cancelled"}">${confirmed ? "Confirmée" : "Annulée"}</span></td>
            <td>${confirmed ? `<button class="btn btn-danger-outline btn-sm cancel-res" data-id="${r.id}">Annuler</button>` : "—"}</td>
          </tr>`;
        }).join("");
      }
      if (pager) {
        const totalPages = Math.max(1, Math.ceil(data.total / data.per_page));
        pager.innerHTML = `<span>Page ${data.page} / ${totalPages} (${data.total} réservation${data.total > 1 ? "s" : ""})</span>
          <div style="display:flex;gap:8px">
            <button class="btn btn-outline btn-sm" id="prev-page" ${data.page <= 1 ? "disabled" : ""}>← Précédent</button>
            <button class="btn btn-outline btn-sm" id="next-page" ${data.page >= totalPages ? "disabled" : ""}>Suivant →</button>
          </div>`;
      }
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="7" class="muted">${esc(err.message)}</td></tr>`;
      toast(err.message, true);
    }
  };

  [searchInput, statusSelect, dateInput].forEach((el) => {
    el?.addEventListener("input", () => { page = 1; loadReservations(); });
    el?.addEventListener("change", () => { page = 1; loadReservations(); });
  });

  pager?.addEventListener("click", (e) => {
    if (e.target.id === "prev-page" && page > 1) { page -= 1; loadReservations(); }
    if (e.target.id === "next-page") { page += 1; loadReservations(); }
  });

  tbody.addEventListener("click", async (e) => {
    const btn = e.target.closest(".cancel-res");
    if (!btn) return;
    const ok = await confirmAction({
      title: "Annuler la réservation",
      message: "Voulez-vous vraiment annuler cette réservation ?",
      confirmLabel: "Annuler la réservation",
      danger: true
    });
    if (!ok) return;
    btn.disabled = true;
    try {
      await AdminService.cancelReservation(Number(btn.dataset.id));
      toast("Réservation annulée.");
      await Promise.all([loadReservations(), loadSummary()]);
    } catch (err) {
      btn.disabled = false;
      toast(err.message, true);
    }
  });

  exportBtn?.addEventListener("click", async () => {
    try {
      await AdminService.exportReservations(currentFilters());
    } catch (err) {
      toast(err.message, true);
    }
  });

  loadSummary();
  loadReservations();
});
