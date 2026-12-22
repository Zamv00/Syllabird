// Finestre in sovrimpressione: scorciatoie, modulo della materia, conferma di eliminazione.
// Una finestra può avere alChiudere(), chiamata quando si chiude senza una scelta, e trattieni(), che
// restituisce true se ci sono modifiche non salvate: allora la finestra resta aperta e lo dice.

let aiutoPrimaFocus = null;
function apriAiuto(id = "aiuto-sc") {
  chiudiAiuto(false);
  aiutoPrimaFocus = document.activeElement;
  const w = document.getElementById(id);
  w.classList.add("open"); w.setAttribute("aria-hidden", "false");
  w.querySelector("[data-chiudi-aiuto]").focus();
}
function chiudiAiuto(ripristina = true) {
  const w = document.querySelector(".aiuto-sc.open");
  if (!w) return false;
  w.classList.remove("open"); w.setAttribute("aria-hidden", "true"); w.trattieni = null;
  const alChiudere = w.alChiudere; w.alChiudere = null;
  if (alChiudere) alChiudere();
  if (ripristina && aiutoPrimaFocus && document.contains(aiutoPrimaFocus)) aiutoPrimaFocus.focus();
  return true;
}
const finestraTrattenuta = () => { const w = document.querySelector(".aiuto-sc.open"); return !!(w && w.trattieni && w.trattieni()); };
const lasciaFinestra = () => finestraTrattenuta() || chiudiAiuto();
document.querySelectorAll(".aiuto-sc").forEach(w => w.addEventListener("click", e => {
  if (e.target === w || e.target.closest("[data-chiudi-aiuto]")) lasciaFinestra();
}));

// Tab resta dentro la finestra aperta: dall'ultimo elemento torna al primo e viceversa
function tieniFuoco(e, finestra) {
  const voci = [...finestra.querySelectorAll("a[href], button, input, select, textarea, summary, iframe")].filter(x => !x.disabled && x.offsetParent !== null);
  const primo = voci[0], ultimo = voci[voci.length - 1], qui = document.activeElement;
  if (!primo || (finestra.contains(qui) && qui !== (e.shiftKey ? primo : ultimo))) return;
  e.preventDefault(); (e.shiftKey ? ultimo : primo).focus();
}

// Domanda con più risposte: si risolve con il valore del pulsante scelto, o null se si chiude
function chiedi({ titolo, testo, pulsanti, annulla = "Annulla" }) {
  $("#scelta-titolo").textContent = titolo;
  $("#scelta-testo").innerHTML = testo;
  $("#scelta-pulsanti").innerHTML = `<button class="btn" data-chiudi-aiuto>${esc(annulla)}</button>` +
    pulsanti.map(p => `<button class="${p.classe || "btn"}" data-scelta="${esc(p.valore)}">${p.testo}</button>`).join("");
  apriAiuto("scelta-sc");
  return new Promise(risolvi => {
    const w = $("#scelta-sc");
    w.scegli = risolvi;
    w.alChiudere = () => risolvi(null);
  });
}
$("#scelta-sc").addEventListener("click", e => {
  const b = e.target.closest("[data-scelta]"), w = $("#scelta-sc");
  if (!b) return;
  w.alChiudere = null; chiudiAiuto(false);
  w.scegli(b.dataset.scelta);
});

let moduloMateria = null;  // { materia: percorso o null, colore: "#..." o null (automatico) }
// Opzioni di anno e semestre, più il valore attuale se è fuori elenco
const opzioni = (elenco, attuale, nome) => [...elenco, ...(attuale && !elenco.includes(attuale) ? [attuale] : [])]
  .map(v => `<option value="${esc(v)}"${v === attuale ? " selected" : ""}>${esc(nome(v))}</option>`).join("");
function disegnaColori() {
  const c = moduloMateria.colore, m = tutteMaterie.find(x => x.path === moduloMateria.materia);
  const auto = m ? `<button type="button" class="btn auto" data-colore="" aria-pressed="${!c}" title="Colore scelto dal portale">Automatico</button>` : "";
  $("#materia-colori").innerHTML = auto + PALETTE.map(p => `<button type="button" style="--c:${p}" data-colore="${p}" aria-pressed="${c === p}" aria-label="Colore ${p}" title="${p}"></button>`).join("") +
    `<label title="Scegli un colore qualsiasi"><input type="color" data-colore-libero value="${c || (m ? m.color : PALETTE[0])}"> altro</label>`;
}
function apriModuloMateria(path = null) {
  const m = path ? tutteMaterie.find(x => x.path === path) : null;
  if (path && !m) return;
  const f = $("#materia-form"), qui = trovaMateria(current);
  // materia nuova: nell'anno e semestre della pagina aperta, altrimenti 1° anno, 1° semestre; primo colore non ancora usato
  const gruppo = m || qui || { anno: ANNI[0], semestre: SEMESTRI[0] };
  moduloMateria = { materia: path, colore: m ? m.colore : (PALETTE.find(p => !tutteMaterie.some(x => x.color.toLowerCase() === p)) || PALETTE[tutteMaterie.length % PALETTE.length]) };
  f.reset();
  f.anno.innerHTML = opzioni(ANNI, gruppo.anno, etichettaAnno);
  f.semestre.innerHTML = opzioni(SEMESTRI, gruppo.semestre, etichettaSemestre);
  f.nome.value = m ? m.nome : "";
  f.cfu.value = m && m.cfu != null ? m.cfu : ""; f.docente.value = m && m.docente || ""; f.nascosta.checked = !!(m && m.nascosta);
  f.repo.value = m ? m.repo.join(", ") : "";
  $("#materia-nascosta").hidden = !m;
  $("#materia-titolo-t").textContent = m ? "Modifica materia" : "Nuova materia";
  $("#materia-invia").textContent = m ? "Salva" : "Crea materia";
  $("#materia-nota").textContent = m ? `Cartella: ${m.path}. Cambiando anno o semestre la cartella resta dov'è: cambia solo dove la vedi nel portale.`
    : "La cartella della materia viene creata accanto alle altre dello stesso anno e semestre.";
  disegnaColori(); erroreModulo("");
  chiudiMenu(); apriAiuto("materia-sc");
  f.nome.focus(); f.nome.select();
}
function erroreModulo(msg, campo) {
  const e = $("#materia-errore"), f = $("#materia-form");
  e.textContent = msg; e.hidden = !msg;
  ["nome", "cfu", "repo"].forEach(n => f[n].removeAttribute("aria-invalid"));
  if (campo) { f[campo].setAttribute("aria-invalid", "true"); f[campo].focus(); }
}
$("#materia-colori").addEventListener("click", e => {
  const b = e.target.closest("button[data-colore]");
  if (!b) return;
  moduloMateria.colore = b.dataset.colore || null; disegnaColori();
  $(`#materia-colori [data-colore="${b.dataset.colore}"]`).focus();
});
$("#materia-colori").addEventListener("input", e => {
  if (!e.target.matches("[data-colore-libero]")) return;
  moduloMateria.colore = e.target.value;
  $("#materia-colori").querySelectorAll("button[data-colore]").forEach(b => b.setAttribute("aria-pressed", "false"));
});
$("#materia-form").addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target, cfu = f.cfu.value.trim();
  if (!f.nome.value.trim()) return erroreModulo("Scrivi il nome della materia", "nome");
  if (cfu && !(+cfu > 0 && +cfu <= 60)) return erroreModulo("I CFU devono essere un numero tra 1 e 60", "cfu");
  // repository: "owner/nome" o link a GitHub, separati da virgole o spazi
  const repo = f.repo.value.split(/[\s,]+/).filter(Boolean)
    .map(r => r.replace(/^(https?:\/\/)?(www\.)?github\.com\//i, "").replace(/\.git$|\/+$/g, ""));
  const errato = repo.find(r => !/^[A-Za-z0-9-]+\/[A-Za-z0-9._-]+$/.test(r));
  if (errato) return erroreModulo(`"${errato}" non è un repository GitHub: scrivilo come owner/nome`, "repo");
  const dati = { nome: f.nome.value.trim(), anno: f.anno.value, semestre: f.semestre.value,
    cfu: cfu ? +cfu : null, docente: f.docente.value.trim(), colore: moduloMateria.colore, repo };
  const modifica = !!moduloMateria.materia;
  if (modifica) Object.assign(dati, { azione: "modifica", materia: moduloMateria.materia, nascosta: f.nascosta.checked });
  else dati.azione = "crea";
  $("#materia-invia").disabled = true;
  const d = await postJSON("/api/materie", dati);
  $("#materia-invia").disabled = false;
  if (!d.ok) return erroreModulo(d.errore || "Salvataggio non riuscito");
  chiudiAiuto(false);
  await ricarica();
  toast(modifica ? (dati.nascosta ? `"${dati.nome}" nascosta: la ritrovi in fondo alla barra laterale` : "Materia aggiornata") : `"${dati.nome}" creata`);
  if (!modifica || current === d.materia) go(d.materia); else render();
});

// Si eliminano solo materie senza file: appunti, slide e codice non vengono mai cancellati
let daEliminare = null;
function apriElimina(path) {
  const m = tutteMaterie.find(x => x.path === path);
  if (!m) return;
  const n = allFiles(m).length;
  daEliminare = { path, puo: !n };
  $("#elimina-titolo").textContent = n ? `Non puoi eliminare "${m.nome}"` : `Eliminare "${m.nome}"?`;
  $("#elimina-testo").innerHTML = n
    ? `La sua cartella contiene <b>${n === 1 ? "1 file" : n + " file"}</b> (appunti, slide o codice), e il portale non li cancella mai. Spostali o eliminali da Esplora file${m.nascosta ? "." : ", oppure nascondi la materia: resterà in fondo alla barra laterale, tra le nascoste."}`
    : `La materia verrà tolta dal portale, insieme alla sua cartella (vuota) e alle sue note. <b>Non si può annullare.</b>`;
  const ok = $("#elimina-ok");
  ok.hidden = !!n && m.nascosta;
  ok.className = n ? "btn primario" : "btn pericolo pieno";
  ok.innerHTML = n ? "Nascondi la materia" : `${ICON_CESTINO} Elimina`;
  chiudiMenu(); apriAiuto("elimina-sc");
}
$("#elimina-ok").addEventListener("click", async () => {
  const { path, puo } = daEliminare, m = tutteMaterie.find(x => x.path === path);
  $("#elimina-ok").disabled = true;
  const d = await postJSON("/api/materie", puo ? { azione: "elimina", materia: path } : { azione: "modifica", materia: path, nascosta: true });
  $("#elimina-ok").disabled = false;
  if (!d.ok) return;
  chiudiAiuto(false);
  await ricarica();
  toast(d.avviso || (puo ? `"${m.nome}" eliminata` : `"${m.nome}" nascosta: la ritrovi in fondo alla barra laterale`), !!d.avviso);
  if (puo && current === path) go("home"); else render();
});
