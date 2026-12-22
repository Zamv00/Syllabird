// Appunti Markdown: editor con anteprima nel visualizzatore, salvataggio automatico, nuovo, rinomina, elimina.
let appunto = null;  // appunto aperto: { path, testo, salvato (testo su disco), mtime, stato, timer, inVolo, coda, conflitto }
let anteprimaInAttesa = false;

const appuntoDaSalvare = a => !!a && !a.remoto && a.testo !== a.salvato;
const cartellaDi = path => path.split("/").slice(0, -1).join("/");

// f.remoto: Markdown di un repository GitHub, solo da leggere
async function apriAppunto(f) {
  const a = appunto = { path: f.path, testo: "", salvato: "", mtime: 0, stato: "", remoto: f.remoto };
  $("#v-md-testo").value = ""; $("#v-md-testo").readOnly = true;  // finché il testo non è arrivato
  $("#v-warn").hidden = true;
  $("#v-md-anteprima").innerHTML = `<div class="vmsg">Caricamento…</div>`;
  try {
    const d = await leggiTesto(f);
    if (appunto !== a) return;  // nel frattempo è stato aperto un altro file
    Object.assign(a, { testo: d.testo, salvato: d.testo, mtime: d.mtime });
    $("#v-md-testo").value = d.testo;
    $("#v-md-testo").readOnly = !!f.remoto || d.troncato;  // salvare un testo troncato taglierebbe il resto
    if (d.troncato) {
      $("#v-warn").textContent = "Appunto molto grande: viene mostrato solo l'inizio e non si può modificare qui."; $("#v-warn").hidden = false;
    }
    scriviAppunto(!f.remoto && !d.troncato && !d.testo.replace(/^#.*\n*/, "").trim());  // appunto vuoto: subito da scrivere
    disegnaAppunto(); statoAppunto();
  } catch (e) {
    $("#v-md-anteprima").innerHTML = `<div class="vmsg">Impossibile leggere l'appunto: ${esc(e.message)}</div>`;
  }
}

function scriviAppunto(si) {
  $("#v-md").classList.toggle("lettura", !si);
  $("#viewer [data-v=md-modo]").textContent = si ? "👁 Solo anteprima" : "✍️ Scrivi";
  if (si) $("#v-md-testo").focus();
}
function disegnaAppunto() {
  if (!appunto) return;
  const r = appunto.remoto;  // immagini e link relativi: dal repository GitHub
  const opzioni = r ? { cartella: cartellaDi(r.percorso), url: p => `https://raw.githubusercontent.com/${r.repo}/HEAD/${percorsoApi(p)}` } : { cartella: cartellaDi(appunto.path) };
  $("#v-md-anteprima").innerHTML = markdown(appunto.testo, opzioni) || `<div class="vmsg">Appunto vuoto</div>`;
  if ($("#v-md-testo").readOnly) $("#v-md-anteprima").querySelectorAll("input[data-riga]").forEach(c => c.disabled = true);
}
function statoAppunto() {
  if (appunto.remoto) return $("#v-meta").textContent = `Markdown su GitHub · ${fmtSize(vFile.size || 0)} · solo lettura`;
  const testi = { attesa: "Modifiche non salvate…", salvataggio: "Salvataggio…", salvato: "Salvato ✓", errore: "Non salvato" };
  $("#v-meta").textContent = testi[appunto.stato] || "Markdown · salvataggio automatico · le immagini si incollano con Ctrl+V";
}

// Un salvataggio alla volta, in coda. Risponde true se il testo è su disco
function salvaAppunto(forza = false, a = appunto) {
  if (!a) return Promise.resolve(true);
  clearTimeout(a.timer); a.timer = null;
  return a.coda = (a.coda || Promise.resolve()).then(() => inviaAppunto(a, forza));
}
async function inviaAppunto(a, forza) {
  if (!appuntoDaSalvare(a) && !forza) return true;
  if (a.conflitto && !forza) return false;  // prima si sceglie quale versione tenere
  const testo = a.testo, stato = s => { a.stato = s; if (appunto === a) statoAppunto(); };
  a.inVolo = true; stato("salvataggio");
  const d = await postJSON("/api/appunti", { azione: "salva", path: a.path, testo, mtime: a.mtime, forza });
  a.inVolo = false; a.conflitto = !!d.conflitto;
  if (d.ok) { a.mtime = d.mtime; a.salvato = testo; }
  stato(!d.ok ? "errore" : appuntoDaSalvare(a) ? "attesa" : "salvato");
  if (appunto === a) {
    if (d.conflitto) $("#v-warn").innerHTML = `${esc(d.errore)}. <button class="btn" data-v="md-ricarica">Ricarica quella salvata</button> <button class="btn" data-v="md-sovrascrivi">Tieni la tua versione</button>`;
    if (d.conflitto || d.ok) $("#v-warn").hidden = d.ok;
  }
  return d.ok;
}
// Salva e poi esegue poi(); se il salvataggio non riesce chiede prima di perdere le modifiche
let inUscita = false;
async function dopoIlSalvataggio(poi) {
  const a = appunto;
  if (inUscita) return;
  inUscita = true;
  try {
    if (!await salvaAppunto(false, a)) {
      const scelta = await chiedi({
        titolo: "Modifiche non salvate", annulla: "Torna all'appunto",
        testo: "Non è stato possibile salvare l'appunto. Se lo chiudi adesso perdi le ultime modifiche: puoi copiare il testo prima di chiudere.",
        pulsanti: [{ valore: "perdi", testo: "Chiudi senza salvare", classe: "btn pericolo pieno" }],
      });
      if (scelta !== "perdi") return;
      a.salvato = a.testo;
    }
  } finally { inUscita = false; }
  if (appunto === a) return poi();
}
// Alla chiusura (le modifiche sono già salvate) aggiorna l'elenco dei file
function chiudiAppunto() {
  if (!appunto) return;
  const { remoto, timer } = appunto;
  clearTimeout(timer); appunto = null;
  if (!remoto) ricarica();
}

$("#v-md-testo").addEventListener("input", e => {
  if (!appunto) return;
  appunto.testo = e.target.value; appunto.stato = "attesa"; statoAppunto();
  clearTimeout(appunto.timer); appunto.timer = setTimeout(() => salvaAppunto(), 800);
  if (!anteprimaInAttesa) {  // al massimo un disegno per fotogramma
    anteprimaInAttesa = true;
    requestAnimationFrame(() => { anteprimaInAttesa = false; disegnaAppunto(); });
  }
});
$("#v-md-anteprima").addEventListener("change", e => {
  const c = e.target.closest("input[data-riga]");
  if (!c || !appunto || $("#v-md-testo").readOnly) return;
  const righe = appunto.testo.split("\n"), i = +c.dataset.riga;
  righe[i] = righe[i].replace(/\[( |x|X)\]/, c.checked ? "[x]" : "[ ]");
  appunto.testo = $("#v-md-testo").value = righe.join("\n");
  salvaAppunto();
});

// Immagine incollata: salvata in "immagini/" accanto all'appunto e inserita nel testo
const due = n => String(n).padStart(2, "0");
$("#v-md-testo").addEventListener("paste", async e => {
  const voce = [...e.clipboardData.items].find(x => x.kind === "file" && x.type.startsWith("image/"));
  if (!voce || !appunto) return;
  e.preventDefault();
  const ext = { "image/png": "png", "image/jpeg": "jpg" }[voce.type];
  if (!ext) return toast("Si possono incollare solo immagini PNG o JPEG", true);
  const t = e.target, d0 = new Date(), a = appunto;
  const nome = `incollata ${d0.getFullYear()}-${due(d0.getMonth() + 1)}-${due(d0.getDate())} ${due(d0.getHours())}.${due(d0.getMinutes())}.${due(d0.getSeconds())}.${ext}`;
  const parti = a.path.split("/");
  toast("Salvataggio dell'immagine…");
  const d = await salvaFile(parti.slice(0, 3).join("/"), [...parti.slice(3, -1), "immagini"].join("/"), new File([voce.getAsFile()], nome, { type: voce.type }), "tieni");
  if (!d.ok) return toast(d.errore, true);
  if (appunto !== a) return;
  t.setRangeText(`![](${encodeURI("immagini/" + d.path.split("/").pop())})`, t.selectionStart, t.selectionEnd, "end");
  t.dispatchEvent(new Event("input"));
});

// Nuovo appunto e rinomina: stessa finestra, la cartella si sceglie solo per un appunto nuovo
let moduloAppunto = null;  // { materia } oppure { rinomina: percorso }
function apriModuloAppunto(dati) {
  const f = $("#appunto-form"), nuovo = !dati.rinomina;
  moduloAppunto = dati; f.reset();
  $("#appunto-titolo-t").textContent = nuovo ? "Nuovo appunto" : "Rinomina appunto";
  $("#appunto-invia").textContent = nuovo ? "Crea" : "Rinomina";
  $("#appunto-cartella").hidden = !nuovo;
  if (nuovo) riempiCartelle(f, tutteMaterie.find(m => m.path === dati.materia), "");
  else { f.cartella.innerHTML = ""; f.nome.value = dati.rinomina.split("/").pop().replace(/\.md$/i, ""); }
  erroreAppunto("");
  chiudiMenu(); apriAiuto("appunto-sc");
  f.nome.focus(); f.nome.select();
}
function erroreAppunto(msg) { $("#appunto-errore").textContent = msg; $("#appunto-errore").hidden = !msg; }

$("#appunto-form").addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target, nome = f.nome.value.trim();
  if (!nome) return erroreAppunto("Scrivi il nome dell'appunto");
  let richiesta;
  if (moduloAppunto.rinomina) {
    if (appunto && appunto.path === moduloAppunto.rinomina && !await salvaAppunto()) return erroreAppunto("Le ultime modifiche non sono salvate: salvale prima di rinominare");
    richiesta = { azione: "rinomina", path: moduloAppunto.rinomina, nome };
  } else {
    const cartella = cartellaScelta(f);
    if (cartella === null) return erroreAppunto("Scrivi il nome della nuova cartella");
    richiesta = { azione: "crea", materia: moduloAppunto.materia, cartella, nome };
  }
  $("#appunto-invia").disabled = true;
  const d = await postJSON("/api/appunti", richiesta);
  $("#appunto-invia").disabled = false;
  if (!d.ok) return erroreAppunto(d.errore);
  chiudiAiuto(false);
  if (moduloAppunto.rinomina) appunto = null;  // già salvato: si riapre con il nome nuovo
  await ricarica();
  apriViewer(d.path);
});

async function eliminaAppunto() {
  const a = appunto;
  if (!a) return;
  const nome = a.path.split("/").pop();
  const ok = await chiedi({
    titolo: `Eliminare "${nome}"?`,
    testo: `L'appunto finisce nel cestino del portale, da cui si può recuperare. Le immagini incollate restano in <b>immagini</b>.`,
    pulsanti: [{ valore: "elimina", testo: `${ICON_CESTINO} Elimina`, classe: "btn pericolo pieno" }],
  });
  if (ok !== "elimina" || appunto !== a) return;
  if (!await salvaAppunto()) return toast("Le ultime modifiche non sono salvate: salvale prima di eliminare", true);
  const d = await postJSON("/api/appunti", { azione: "elimina", path: a.path });
  if (!d.ok) return;
  a.salvato = a.testo; appunto = null; chiudiViewer();
  await ricarica();
  toast(`"${nome}" è nel cestino`, false, d.cestino && { testo: "Annulla", fai: () => ripristina(d.cestino) });
}

document.addEventListener("click", e => {
  const b = e.target.closest("[data-nuovo-appunto]");
  if (b) apriModuloAppunto({ materia: b.dataset.nuovoAppunto });
});
// Come per le note: vedi chiusuraSicura() in note.js
window.addEventListener("beforeunload", e => { if (appuntoDaSalvare(appunto) && !chiusuraSicura(appunto)) e.preventDefault(); });
window.addEventListener("pagehide", () => {
  if (appuntoDaSalvare(appunto) && chiusuraSicura(appunto)) fetch("/api/appunti", { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ azione: "salva", path: appunto.path, testo: appunto.testo, mtime: appunto.mtime }) });
});

// Word -> Markdown: il server crea il .md accanto al Word (che resta com'è) e le immagini in "immagini/"
async function convertiInMarkdown(f) {
  const nome = f.path.split("/").pop(), md = nome.replace(/\.docx$/i, ".md");
  const ok = await chiedi({
    titolo: `Convertire "${nome}" in Markdown?`,
    testo: `Viene creato l'appunto <b>${esc(md)}</b> nella stessa cartella, da modificare nel portale; le immagini vanno in <b>immagini</b>. Il Word resta com'è.`,
    pulsanti: [{ valore: "converti", testo: "⇄ Converti", classe: "btn primario" }],
  });
  if (ok !== "converti") return;
  const invia = se_esiste => fetch("/api/converti", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path: f.path, se_esiste }) })
    .then(r => r.json()).catch(() => ({ ok: false, errore: "il portale non risponde" }));
  toast("Conversione in corso…");
  let d = await invia("chiedi");
  if (d.esiste) {
    const scelta = await chiedi({
      titolo: "Appunto già presente", testo: `C'è già <b>${esc(md)}</b>. Vuoi sostituirlo o tenere entrambi?`,
      pulsanti: [{ valore: "tieni", testo: "Tieni entrambi" }, { valore: "sostituisci", testo: "Sostituisci", classe: "btn primario" }],
    });
    if (!scelta) return;
    d = await invia(scelta);
  }
  if (!d.ok) return toast(d.errore || "Conversione non riuscita", true);
  await ricarica();
  apriViewer(d.path);
  toast(d.avvisi.length ? "Convertito, ma: " + d.avvisi.join("; ") : `Convertito in ${d.path.split("/").pop()}`, d.avvisi.length > 0);
}
