// Note rapide di una materia (Note.md) in un pannello laterale, apribile dalla materia e dal visualizzatore.
// Si salvano da sole mentre si scrive.
// percorso materia -> { testo, salvato (testo su disco), mtime, caricato, modifica, stato, timer, inVolo, ancora, conflitto }
const note = {};
const noteDaSalvare = n => n.caricato && n.testo !== n.salvato;
function corpoNote(path) {
  const n = note[path];
  if (n && n.illeggibile) return `<div class="note-anteprima"><span class="vuoto">Impossibile leggere le note.</span> <button class="btn" data-note-ricarica>Riprova</button></div>`;
  if (!n || !n.caricato) return `<div class="note-anteprima"><span class="vuoto">Caricamento…</span></div>`;
  const stato = n.stato === "errore" ? `<span class="stato errore">Non salvato <button class="btn" data-note-salva>Riprova</button></span>`
    : `<span class="stato">${{ attesa: "Modifiche non salvate…", salvataggio: "Salvataggio…", salvato: "Salvato ✓" }[n.stato] || (n.mtime ? "Note.md nella cartella della materia" : "Le note vengono salvate in Note.md nella cartella della materia")}</span>`;
  const conflitto = n.conflitto ? `<div class="note-conflitto">Note.md è cambiato fuori dal portale: le tue modifiche non sono ancora salvate.
    <button class="btn" data-note-scelta="salvata">Usa quella salvata</button> <button class="btn" data-note-scelta="mia">Tieni la tua versione</button></div>` : "";
  const barra = conflitto + `<div class="note-barra">${stato}<button class="btn" data-note-modo="${esc(path)}">${n.modifica ? "👁 Anteprima" : "✏️ Modifica"}</button></div>`;
  if (n.modifica) return barra + `<textarea data-note="${esc(path)}" spellcheck="true" placeholder="Dubbi da chiedere al prof, esercizi da rifare, cose da ripassare…&#10;&#10;- [ ] esercizio 3 del 10/12&#10;## Da chiedere">${esc(n.testo)}</textarea>
    <div class="aiuto-md"># titolo · - elenco · - [ ] da fare · **grassetto** · \`codice\` · si salva da solo</div>`;
  return barra + `<div class="note-anteprima md" data-note-anteprima="${esc(path)}" title="Doppio clic per modificare">${n.testo.trim() ? markdown(n.testo, { cartella: path, livello: 2 }) : `<span class="vuoto">Nessuna nota. Premi Modifica per scrivere dubbi, esercizi da rifare o cose da ripassare.</span>`}</div>`;
}
// Cose ancora da fare: caselle "- [ ]" non spuntate (stessa regola di DA_FARE in backend/note.py)
const daFare = testo => (testo.match(/^\s*[-*+]\s+\[ \]/gm) || []).length;
const contaDaFare = path => note[path] && note[path].caricato ? daFare(note[path].testo) : (noteDaFare[path] || 0);
const pallinoNote = path => { const n = contaDaFare(path); return `<span class="numero" data-pallino-note="${esc(path)}"${n ? "" : " hidden"}>${n}</span>`; };
function aggiornaPallini(path) {
  const n = contaDaFare(path);
  document.querySelectorAll("[data-pallino-note]").forEach(p => { if (p.dataset.pallinoNote === path) { p.textContent = n; p.hidden = !n; } });
}

const pannello = $("#pannello-note");
const pannelloAperto = () => pannello.classList.contains("open");
function apriNote(path) {
  const m = tutteMaterie.find(x => x.path === path);
  if (!m) return;
  if (!note[path] || !noteDaSalvare(note[path])) caricaNote(path);  // rilette ogni volta: possono essere cambiate fuori
  $("#pn-materia").textContent = m.nome;
  $("#pn-materia").style.setProperty("--c", m.color);
  $("#note").dataset.materia = path;
  aggiornaNote(path);
  pannello.classList.add("open"); pannello.setAttribute("aria-hidden", "false");
  const t = $("#note textarea"); (t || $("#pn-chiudi")).focus();
}
function chiudiNote() {
  if (!pannelloAperto()) return false;
  const path = $("#note").dataset.materia, n = note[path];
  if (n && noteDaSalvare(n) && !n.conflitto) salvaNote(path);  // se non riesce, il testo resta qui alla riapertura
  pannello.classList.remove("open"); pannello.setAttribute("aria-hidden", "true");
  return true;
}
function aggiornaNote(path, soloStato = false) {
  const sez = $("#note");
  aggiornaPallini(path);
  if (sez.dataset.materia !== path) return;
  if (soloStato) { const vecchio = sez.querySelector(".note-barra .stato"), nuovo = document.createElement("div"); nuovo.innerHTML = corpoNote(path); vecchio && vecchio.replaceWith(nuovo.querySelector(".stato")); return; }
  const t = sez.querySelector("textarea"), cursore = t && t === document.activeElement && t.selectionStart;
  sez.innerHTML = corpoNote(path);
  const nuovo = sez.querySelector("textarea");
  if (nuovo && typeof cursore === "number") { nuovo.focus(); nuovo.setSelectionRange(cursore, cursore); }
}
// Nel visualizzatore: note della materia del file aperto
function pulsanteNoteViewer() {
  const b = $("#viewer [data-v=note]"), m = vFile && !vFile.remoto && tutteMaterie.find(x => vFile.path.startsWith(x.path + "/"));
  b.hidden = !m;
  if (m) { b.dataset.apriNote = m.path; b.innerHTML = "📝 Note" + pallinoNote(m.path); }
}
$("#pn-chiudi").addEventListener("click", chiudiNote);
$("#note").addEventListener("click", e => {  // Modifica / Anteprima, errori e conflitti
  const aperta = $("#note").dataset.materia, scelta = e.target.closest("[data-note-scelta]");
  if (e.target.closest("[data-note-ricarica]")) return caricaNote(aperta);
  if (e.target.closest("[data-note-salva]")) return salvaNote(aperta);
  if (scelta) return risolviConflitto(aperta, scelta.dataset.noteScelta === "mia");
  const nm = e.target.closest("[data-note-modo]");
  if (!nm) return;
  const path = nm.dataset.noteModo, n = note[path];
  if (n.timer) salvaNote(path);
  n.modifica = !n.modifica; aggiornaNote(path);
  if (n.modifica) { const t = $("#note textarea"); t.focus(); t.setSelectionRange(t.value.length, t.value.length); }
});
document.addEventListener("click", e => {
  const b = e.target.closest("[data-apri-note]");
  if (b) { e.stopPropagation(); return pannelloAperto() && $("#note").dataset.materia === b.dataset.apriNote ? chiudiNote() : apriNote(b.dataset.apriNote); }
  if (pannelloAperto() && !pannello.contains(e.target) && e.target.isConnected && !e.target.closest(".aiuto-sc,.menu-livello")) chiudiNote();
}, true);
async function caricaNote(path) {
  const n = note[path] = { testo: "", salvato: "", mtime: 0, caricato: false, modifica: !!(note[path] && note[path].modifica), stato: "" };
  aggiornaNote(path);
  try {
    const d = await fetch("/api/note?materia=" + encodeURIComponent(path)).then(r => r.json());
    if (!d.ok) throw new Error(d.errore);
    Object.assign(n, { testo: d.testo, salvato: d.testo, mtime: d.mtime, caricato: true, modifica: n.modifica || !d.testo.trim() });
  } catch (e) { n.illeggibile = true; }
  aggiornaNote(path);
  const t = $("#note textarea");
  if (t && pannelloAperto() && $("#note").dataset.materia === path) t.focus();
}
async function salvaNote(path) {
  const n = note[path];
  clearTimeout(n.timer); n.timer = null;
  if (n.conflitto) return;  // prima si sceglie quale versione tenere
  if (n.inVolo) { n.ancora = true; return; }
  const testo = n.testo;
  n.inVolo = true; n.stato = "salvataggio"; aggiornaNote(path, true);
  const d = await postJSON("/api/note", { materia: path, testo, mtime: n.mtime });
  n.inVolo = false;
  if (d.ok) { n.mtime = d.mtime; n.salvato = testo; n.stato = n.ancora ? "attesa" : "salvato"; }
  else if (d.conflitto) { Object.assign(n, { conflitto: { testo: d.testo, mtime: d.mtime }, stato: "attesa", ancora: false }); return aggiornaNote(path); }
  else n.stato = "errore";
  aggiornaNote(path, true);
  if (n.ancora) { n.ancora = false; salvaNote(path); }
}
function risolviConflitto(path, mia) {
  const n = note[path], c = n.conflitto;
  n.conflitto = null; n.mtime = c.mtime; n.salvato = c.testo; n.stato = "";
  if (!mia) n.testo = c.testo;
  aggiornaNote(path);
  if (noteDaSalvare(n)) salvaNote(path);
}
document.addEventListener("input", e => {
  const t = e.target.closest("textarea[data-note]");
  if (!t) return;
  const n = note[t.dataset.note];
  n.testo = t.value; n.stato = "attesa"; aggiornaNote(t.dataset.note, true);
  clearTimeout(n.timer); n.timer = setTimeout(() => salvaNote(t.dataset.note), 800);
});
document.addEventListener("change", e => {
  const c = e.target.closest("[data-note-anteprima] input[data-riga]");
  if (!c) return;
  const path = c.closest("[data-note-anteprima]").dataset.noteAnteprima, n = note[path], righe = n.testo.split("\n"), i = +c.dataset.riga;
  righe[i] = righe[i].replace(/\[( |x|X)\]/, c.checked ? "[x]" : "[ ]");
  n.testo = righe.join("\n"); salvaNote(path);
});
document.addEventListener("dblclick", e => {
  const a = e.target.closest("[data-note-anteprima]");
  if (!a || e.target.closest("a,input,label")) return;
  note[a.dataset.noteAnteprima].modifica = true; aggiornaNote(a.dataset.noteAnteprima);
  const t = $("#note textarea"); t && t.focus();
});
// Chiudendo la pagina le modifiche in sospeso partono da sole; se non possono arrivare il browser chiede conferma
// (oltre 64 KB il browser non invia una richiesta mentre la pagina si chiude)
const chiusuraSicura = x => !x.inVolo && !x.conflitto && x.stato !== "errore" && x.testo.length < 20000;
window.addEventListener("beforeunload", e => { if (Object.values(note).some(n => noteDaSalvare(n) && !chiusuraSicura(n))) e.preventDefault(); });
window.addEventListener("pagehide", () => Object.entries(note).forEach(([path, n]) => {
  if (noteDaSalvare(n) && chiusuraSicura(n)) fetch("/api/note", { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ materia: path, testo: n.testo, mtime: n.mtime }) });
}));
