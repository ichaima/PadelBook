document.addEventListener("DOMContentLoaded", () => {
  const { esc, fmt, fmtDate, toast } = window.PBUI;
  const daysSelect = document.getElementById("stats-days");
  const dateBtn = document.getElementById("today-label");
  if (dateBtn) {
    dateBtn.textContent = new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "long", year: "numeric" }).format(new Date());
  }

  const kpiCards = document.querySelectorAll(".stats-grid .stat-card");
  const barsContainer = document.getElementById("activity-bars");
  const yAxis = document.getElementById("activity-y");
  const donutCenter = document.getElementById("donut-center");
  const donutEl = document.querySelector(".payment-donut");
  const legendOnline = document.getElementById("legend-online");
  const legendOnsite = document.getElementById("legend-onsite");
  const recentBody = document.getElementById("recent-reservations-body");

  const deltaText = (pct) => {
    if (pct === null || pct === undefined) return { text: "Ce mois", cls: "muted" };
    const sign = pct >= 0 ? "↑" : "↓";
    return { text: `${sign} ${Math.abs(pct)}% ce mois`, cls: pct >= 0 ? "positive" : "muted" };
  };

  const loadStats = async () => {
    const days = Number(daysSelect?.value || 7);
    try {
      const s = await AdminService.getStats(days);

      // KPIs
      const uD = deltaText(s.users.delta_pct);
      kpiCards[0].querySelector("strong").textContent = String(s.users.total);
      kpiCards[0].querySelector("small").className = uD.cls;
      kpiCards[0].querySelector("small").textContent = uD.text;

      const rD = deltaText(s.reservations.delta_pct);
      kpiCards[1].querySelector("strong").textContent = String(s.reservations.this_month);
      kpiCards[1].querySelector("small").className = rD.cls;
      kpiCards[1].querySelector("small").textContent = rD.text;

      kpiCards[2].querySelector("strong").textContent = String(s.courts.active);
      kpiCards[2].querySelector("small").textContent = `Sur ${s.courts.total} terrains`;

      const revD = deltaText(s.revenue.delta_pct);
      kpiCards[3].querySelector("strong").textContent = `${fmt(s.revenue.this_month)} TND`;
      kpiCards[3].querySelector("small").className = revD.cls;
      kpiCards[3].querySelector("small").textContent = revD.text;

      // Activity bar chart
      const maxVal = Math.max(4, ...s.activity.map((a) => a.reservations));
      if (yAxis) {
        yAxis.innerHTML = [maxVal, Math.round(maxVal * 0.75), Math.round(maxVal * 0.5), Math.round(maxVal * 0.25), 0]
          .map((v) => `<span>${v}</span>`).join("");
      }
      if (barsContainer) {
        const items = days > 10 ? s.activity.slice(-14) : s.activity;
        barsContainer.innerHTML = items.map((a) => {
          const pct = Math.max(4, Math.round((a.reservations / maxVal) * 100));
          const d = new Date(`${a.date}T00:00:00`);
          const lbl = new Intl.DateTimeFormat("fr-FR", { weekday: "short" }).format(d).replace(".", "").toUpperCase();
          return `<div style="--bar-height:${pct}%" title="${a.date} : ${a.reservations} réservation(s)"><i></i><small>${esc(lbl)}</small></div>`;
        }).join("");
      }

      // Payment distribution (online paid vs refunded)
      const onlinePct = s.payment_distribution?.online ?? 100;
      const refundPct = s.payment_distribution?.refunded ?? 0;
      if (donutCenter) donutCenter.innerHTML = `<strong>${fmt(s.revenue.total_paid ?? s.revenue.this_month)}</strong><small>TND encaissés</small>`;
      if (donutEl) donutEl.style.background = `conic-gradient(var(--primary) 0 ${onlinePct}%, var(--gold) ${onlinePct}% 100%)`;
      if (legendOnline) legendOnline.textContent = `${onlinePct}%`;
      if (legendOnsite) legendOnsite.textContent = `${refundPct}%`;
    } catch (err) {
      toast(err.message, true);
    }
  };

  const loadRecent = async () => {
    if (!recentBody) return;
    try {
      const res = await AdminService.getReservations({ per_page: 5 });
      if (!res.items.length) {
        recentBody.innerHTML = '<tr><td colspan="5" class="muted">Aucune réservation récente.</td></tr>';
        return;
      }
      recentBody.innerHTML = res.items.map((r) => {
        const pillCls = r.status === "confirmed" ? "confirmed" : "cancelled";
        const pillTxt = r.status === "confirmed" ? "Confirmée" : "Annulée";
        return `<tr>
          <td><strong>${esc(r.user?.name || "—")}</strong><small>${esc(r.user?.email || "")}</small></td>
          <td>${esc(r.club.name)} · ${esc(r.court.name)}</td>
          <td>${esc(fmtDate(r.date))} · ${esc(r.start_time)}</td>
          <td>${fmt(r.total_price)} TND</td>
          <td><span class="status-pill ${pillCls}">${pillTxt}</span></td>
        </tr>`;
      }).join("");
    } catch (err) {
      recentBody.innerHTML = `<tr><td colspan="5" class="muted">${esc(err.message)}</td></tr>`;
    }
  };

  daysSelect?.addEventListener("change", loadStats);
  loadStats();
  loadRecent();
});
