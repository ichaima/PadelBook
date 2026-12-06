document.addEventListener("DOMContentLoaded", () => {
 const toast = (message, error=false) => { const region=document.getElementById("toast-region"); if(!region)return; const el=document.createElement("div"); el.className=`toast ${error?"error":""}`; el.textContent=message; region.append(el); setTimeout(()=>el.remove(),3200); };
 document.getElementById("sidebar-toggle")?.addEventListener("click",()=>document.getElementById("sidebar")?.classList.toggle("open"));
 // Demo mode makes the UI testable before the Flask API is connected.
 document.querySelectorAll(".favorite-btn").forEach(btn=>btn.addEventListener("click",()=>{btn.classList.toggle("active");btn.textContent=btn.classList.contains("active")?"♥":"♡";}));
 const search = document.getElementById("court-search");
 const locationFilter = document.getElementById("court-location");
 const sort = document.getElementById("court-sort");
 const grid = document.getElementById("court-grid");
 const filterCourts = () => {
  if(!grid)return; const cards=[...grid.querySelectorAll(".court-card")]; const q=(search?.value||"").toLowerCase(); const loc=locationFilter?.value||"";
  cards.forEach(card=>card.hidden=!(card.dataset.name.toLowerCase().includes(q)&&(!loc||card.dataset.location===loc)));
  if(sort?.value==="price"||sort?.value==="rating") cards.sort((a,b)=>sort.value==="price"?+a.dataset.price-+b.dataset.price:+b.dataset.rating-+a.dataset.rating).forEach(c=>grid.append(c));
 };
 [search,locationFilter,sort].forEach(el=>el?.addEventListener("input",filterCourts));
 document.getElementById("clear-filters")?.addEventListener("click",()=>{if(search)search.value="";if(locationFilter)locationFilter.value="";if(sort)sort.value="recommended";filterCourts();});
 document.querySelectorAll("[data-tabs] button").forEach(btn=>btn.addEventListener("click",()=>{
  document.querySelectorAll("[data-tabs] button").forEach(b=>b.classList.toggle("active",b===btn));
  document.querySelectorAll("#reservation-rows tr").forEach(row=>row.hidden=btn.dataset.tab!=="all"&&row.dataset.status!==btn.dataset.tab);
 }));
 document.querySelectorAll(".cancel-reservation").forEach(btn=>btn.addEventListener("click",()=>{if(confirm("Voulez-vous vraiment annuler cette réservation ?")){btn.closest("tr").querySelector(".status-pill").className="status-pill cancelled";btn.closest("tr").querySelector(".status-pill").textContent="Annulée";btn.remove();toast("Réservation annulée en mode démonstration.");}}));
 document.querySelectorAll("[data-open-modal]").forEach(btn=>btn.addEventListener("click",()=>document.getElementById(btn.dataset.openModal)?.classList.add("open")));
 document.querySelectorAll("[data-close-modal]").forEach(btn=>btn.addEventListener("click",()=>btn.closest(".modal-backdrop")?.classList.remove("open")));
 document.querySelectorAll(".modal-backdrop").forEach(bg=>bg.addEventListener("click",e=>{if(e.target===bg)bg.classList.remove("open");}));
 document.querySelectorAll(".join-match").forEach(btn=>btn.addEventListener("click",()=>{btn.textContent="Demande envoyée";btn.disabled=true;toast("Demande de participation enregistrée en démo.");}));
 document.getElementById("create-match-form")?.addEventListener("submit",e=>{e.preventDefault();e.currentTarget.closest(".modal-backdrop").classList.remove("open");e.currentTarget.reset();toast("Match créé en mode démonstration.");});
 document.querySelectorAll(".demo-form").forEach(form=>form.addEventListener("submit",e=>{e.preventDefault();form.closest(".modal-backdrop").classList.remove("open");form.reset();toast("Enregistrement simulé. Connectez l'API pour sauvegarder les données.");}));
 document.getElementById("booking-duration")?.addEventListener("change",e=>{document.getElementById("booking-total").textContent=(40*Number(e.target.value)).toFixed(0)+" TND";});
 document.getElementById("booking-date")?.setAttribute("min",new Date().toISOString().split("T")[0]);
 document.getElementById("booking-form")?.addEventListener("submit",e=>{e.preventDefault();const date=document.getElementById("booking-date").value;const time=document.getElementById("booking-time").value;if(!date||!time){toast("Veuillez choisir une date et un horaire.",true);return;}toast("Créneau sélectionné. La création réelle nécessite la connexion à l'API.");});
 document.getElementById("save-profile")?.addEventListener("click",()=>toast("Profil prêt à être enregistré via l'API Flask."));
 document.getElementById("admin-search")?.addEventListener("input",e=>{const q=e.target.value.toLowerCase();document.querySelectorAll(".searchable-rows tr").forEach(row=>row.hidden=!row.textContent.toLowerCase().includes(q));});
 document.querySelectorAll(".row-action").forEach(btn=>btn.addEventListener("click",()=>toast("Les actions détaillées seront reliées aux endpoints administrateur.")));
});