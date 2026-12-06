document.addEventListener("DOMContentLoaded", () => {
  const { esc, fmt, fmtDate, confirmAction, toast } = window.PBUI;
  const tbody = document.getElementById("payments-tbody");
  const methodSelect = document.getElementById("filter-method");
  const statusSelect = document.getElementById("filter-status");
  const exportBtn = document.getElementById("export-payments");
  const pager = document.getElementById("payments-pager");
  const statCards = document.querySelectorAll(".stats-grid .stat-card");

  let page = 1;
  const statusPill = {
    paid: ["confirmed", "Payé"],
    pending: ["pending", "En attente"],
    cancelled: ["cancelled", "Annulé"],
    refunded: ["cancelled", "Remboursé"]
  };

  const currentFilters = () => ({
    method: methodSelect?.value || "",
    status: statusSelect?.value || ""
  });

  const loadPayments = async () => {
    tbody.innerHTML = '<tr><td colspan="8" class="muted">Chargement…</td></tr>';
    try {
      const data = await AdminService.getPayments({ ...currentFilters(), page, per_page: 15 });
      const sum = data.summary || {};

      if (statCards[0]) statCards[0].querySelector("strong").innerHTML = `${fmt(sum.total_paid)} <small>TND</small>`;
      if (statCards[1]) statCards[1].querySelector("strong").innerHTML = `${fmt(sum.paid_by_method?.online ?? sum.total_paid)} <small>TND</small>`;
      if (statCards[2]) {
        statCards[2].querySelector("strong").innerHTML = `${fmt(sum.total_refunded ?? 0)} <small>TND</small>`;
        statCards[2].querySelector("small.muted").textContent = `${sum.refunded_count ?? 0} remboursement(s)`;
      }
      if (statCards[3]) {
        statCards[3].querySelector("strong").textContent = String(sum.paid_count ?? 0);
      }

      if (!data.items.length) {
        tbody.innerHTML = '<tr><td colspan="8" class="muted">Aucune transaction trouvée.</td></tr>';
      } else {
        tbody.innerHTML = data.items.map((p) => {
          const [pillCls, pillTxt] = statusPill[p.status] || ["pending", p.status];
          let action = "—";
          if (p.status === "paid") {
            action = `<button class="btn btn-danger-outline btn-sm refund-pay" data-id="${p.id}">Rembourser</button>`;
          }
          const cardInfo = p.card_last4 ? `${esc(p.card_brand || "Carte")} •••• ${esc(p.card_last4)}` : "En ligne";
          return `<tr>
            <td><strong>#${esc(p.reference)}</strong></td>
            <td><strong>${esc(p.user?.name || "—")}</strong><small>${esc(p.user?.email || "")}</small></td>
            <td>#${esc(p.reservation_reference || `PB-${p.reservation_id}`)}</td>
            <td>${esc(fmtDate((p.created_at || "").slice(0, 10)))}</td>
            <td>${cardInfo}${p.promo_code ? `<small style="color:#278653">Promo ${esc(p.promo_code)}</small>` : ""}</td>
            <td><strong>${fmt(p.amount)} TND</strong></td>
            <td><span class="status-pill ${pillCls}">${pillTxt}</span></td>
            <td>${action}</td>
          </tr>`;
        }).join("");
      }

      if (pager) {
        const totalPages = Math.max(1, Math.ceil(data.total / data.per_page));
        pager.innerHTML = `<span>Page ${data.page} / ${totalPages} (${data.total} transaction${data.total > 1 ? "s" : ""})</span>
          <div style="display:flex;gap:8px">
            <button class="btn btn-outline btn-sm" id="prev-page" ${data.page <= 1 ? "disabled" : ""}>← Précédent</button>
            <button class="btn btn-outline btn-sm" id="next-page" ${data.page >= totalPages ? "disabled" : ""}>Suivant →</button>
          </div>`;
      }
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="8" class="muted">${esc(err.message)}</td></tr>`;
      toast(err.message, true);
    }
  };

  [methodSelect, statusSelect].forEach((el) => {
    el?.addEventListener("change", () => { page = 1; loadPayments(); });
  });

  pager?.addEventListener("click", (e) => {
    if (e.target.id === "prev-page" && page > 1) { page -= 1; loadPayments(); }
    if (e.target.id === "next-page") { page += 1; loadPayments(); }
  });

  tbody.addEventListener("click", async (e) => {
    const paidBtn = e.target.closest(".mark-paid");
    const refundBtn = e.target.closest(".refund-pay");
    const btn = paidBtn || refundBtn;
    if (!btn) return;
    btn.disabled = true;
    try {
      if (paidBtn) {
        await AdminService.markPaymentPaid(Number(btn.dataset.id));
        toast("Paiement validé comme encaissé.");
      } else {
        const ok = await confirmAction({
          title: "Confirmer le remboursement",
          message: "Confirmer le remboursement de ce paiement ?",
          confirmLabel: "Rembourser",
          danger: true
        });
        if (!ok) { btn.disabled = false; return; }
        await AdminService.refundPayment(Number(btn.dataset.id));
        toast("Paiement remboursé.");
      }
      await loadPayments();
    } catch (err) {
      btn.disabled = false;
      toast(err.message, true);
    }
  });

  exportBtn?.addEventListener("click", async () => {
    try {
      await AdminService.exportPayments(currentFilters());
    } catch (err) {
      toast(err.message, true);
    }
  });

  loadPayments();
});
