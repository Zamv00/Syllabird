// Aggiunta ed eliminazione delle scadenze (esami e consegne), salvate in materie.json.
const oggiISO = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };

function apriModuloScadenza(path = null) {
  const f = $("#scadenza-form"), qui = path || (trovaMateria(current) ? current : "");
  f.materia.innerHTML = tutteMaterie.filter(m => !m.nascosta || m.path === qui).map(m => `<option value="${esc(m.path)}"${m.path === qui ? " selected" : ""}>${esc(m.nome)}</option>`).join("");
  f.data.value = ""; f.data.min = oggiISO(); f.tipo.value = "scritto"; f.ora.value = ""; f.note.value = "";
  erroreScadenza("");
  chiudiMenu(); apriAiuto("scadenza-sc");
  f.data.focus();
}
function erroreScadenza(msg, campo) {
  const e = $("#scadenza-errore"), f = $("#scadenza-form");
  e.textContent = msg; e.hidden = !msg;
  f.data.removeAttribute("aria-invalid");
  if (campo) { f[campo].setAttribute("aria-invalid", "true"); f[campo].focus(); }
}

$("#scadenza-form").addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target;
  if (!f.materia.value) return erroreScadenza("Non ci sono materie a cui aggiungere la scadenza");
  if (!f.data.value) return erroreScadenza("Scegli la data", "data");
  if (f.data.value < oggiISO()) return erroreScadenza("La data è già passata", "data");
  const dati = { azione: "aggiungi-scadenza", materia: f.materia.value, data: f.data.value, tipo: f.tipo.value, ora: f.ora.value, note: f.note.value.trim() };
  $("#scadenza-invia").disabled = true;
  const d = await postJSON("/api/materie", dati);
  $("#scadenza-invia").disabled = false;
  if (!d.ok) return erroreScadenza(d.errore || "Salvataggio non riuscito");
  chiudiAiuto(false);
  await ricarica();
  toast(`Scadenza aggiunta: ${NOMI_SCADENZA[dati.tipo]} di ${tutteMaterie.find(m => m.path === dati.materia).nome}`);
});

async function eliminaScadenza(b) {
  const m = tutteMaterie.find(x => x.path === b.dataset.materia);
  const s = { data: b.dataset.data, tipo: b.dataset.tipo, ...(b.dataset.ora && { ora: b.dataset.ora }) };
  const quando = dataLocale(s.data).toLocaleDateString("it-IT", { day: "numeric", month: "long", year: "numeric" });
  const ok = await chiedi({
    titolo: "Eliminare la scadenza?",
    testo: `<b>${esc(NOMI_SCADENZA[s.tipo])}</b> di <b>${esc(m ? m.nome : "")}</b>, ${esc(quando)}${s.ora ? ", ore " + esc(s.ora) : ""}.`,
    pulsanti: [{ valore: "elimina", testo: `${ICON_CESTINO} Elimina`, classe: "btn pericolo pieno" }],
  });
  if (ok !== "elimina") return;
  const d = await postJSON("/api/materie", { azione: "elimina-scadenza", materia: b.dataset.materia, scadenza: s });
  if (!d.ok) return;
  await ricarica();
  toast("Scadenza eliminata");
}

$("#main").addEventListener("click", e => {
  const agg = e.target.closest("[data-aggiungi-scadenza]"), el = e.target.closest("[data-elimina-scadenza]");
  if (agg) apriModuloScadenza(agg.dataset.aggiungiScadenza || null);
  if (el) eliminaScadenza(el);
});
