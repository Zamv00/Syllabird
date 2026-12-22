// Home: materie, ultimo file aperto, scadenze.

function sezioneMaterie() {
  if (!materie.length) return `<h2 class="title">Le tue materie</h2><section class="block"><div class="vuoto-materie">
    <p>Nessuna materia ancora. Crea la prima: scegli in che anno e semestre metterla, poi aggiungi i file nella sua cartella.</p>
    <button class="btn primario" data-nuova-materia>＋ Crea la prima materia</button>${tutteMaterie.length ? "" : ` <button class="btn" data-esempio="aggiungi">Prova con un esempio</button>`}</div></section>`;
  return `<h2 class="title">Le tue materie</h2><div class="materie">${materie.map(m => {
    const p = m.prog, mancanti = p ? p.argomenti.filter(a => a.stato === "mancante").map(a => a.nome) : [];
    const pr = preparazione(m);
    const tip = !p ? "Programma non definito: aggiungilo dalla pagina della materia"
      : `Anello esterno: argomenti negli appunti · anello interno: preparazione ${Math.round(pr.percentuale)}%\n` +
        (mancanti.length ? `Mancano ${mancanti.length} argomenti:\n• ` + mancanti.slice(0, 10).join("\n• ") + (mancanti.length > 10 ? "\n…" : "") : "Tutti gli argomenti coperti!");
    const fs = allFiles(m), n = t => fs.filter(f => f.tipo === t).length;
    const conta = (k, uno, tanti) => k && k + " " + (k === 1 ? uno : tanti);
    const file = [conta(fs.filter(f => f.tipo === "word" || f.ext.toLowerCase() === "md").length, "appunto", "appunti"), conta(n("pdf") + n("slide"), "slide/pdf", "slide/pdf"), conta(n("codice"), "esercizio", "esercizi")].filter(Boolean);
    return `<div class="materia" style="--c:${m.color}" data-go="${esc(m.path)}" tabindex="0" role="link" aria-label="Apri ${esc(m.nome)}">
      <button class="anello-btn" data-avanz="${esc(m.path)}" title="${esc(tip)}" aria-label="${esc(m.nome)}: ${p ? Math.round(p.percentuale) + "% del programma, vedi il dettaglio" : "programma non definito"}">${cerchio(m)}</button>
      <div class="testo"><h3>${esc(m.nome)}</h3>
        <p class="arg">${p ? `${p.coperti} di ${p.totale} argomenti` : "programma non definito"}</p>
        ${p ? `<p class="prep" title="Sicuro = 100%, ok = 2/3, da ripassare = 1/3, non valutato = 0"><span class="pallino-prep"></span>Preparazione ${Math.round(pr.percentuale)}%${pr.ripassare.length ? ` · ${pr.ripassare.length} da ripassare` : ""}</p>` : ""}
        <p>${esc(file.join(" · ") || "nessun file")}</p>
        ${noteDaFare[m.path] || contaDaFare(m.path) ? `<button class="note-card" data-apri-note="${esc(m.path)}" title="Apri le note">📝 ${contaDaFare(m.path)} da fare nelle note</button>` : ""}
        <p>${esc([etichettaAnno(m.anno) + ", " + etichettaSemestre(m.semestre), ...infoMateria(m)].join(" · "))}</p></div></div>`;
  }).join("")}</div>`;
}
function riquadroRiprendi(f) {
  if (!f) return "";
  const m = materiaOf(f.path), t = TIPI[f.tipo];
  const dove = [m && m.nome, ...f.path.split("/").slice(m ? m.path.split("/").length : 0, -1)].filter(Boolean).join(" › ");
  return `<div class="riprendi" style="--c:${m ? m.color : "var(--accent)"}" data-riprendi="${esc(f.path)}" data-nome="${esc(prettify(f.nome))}" tabindex="0" role="button" title="Riapri ${esc(prettify(f.nome))}">
    <div class="ic" style="background:${t.color}">${f.tipo === "codice" ? f.ext.toUpperCase() : t.label}</div>
    <div class="testo"><div class="lbl">Riprendi da dove avevi lasciato</div><b>${esc(prettify(f.nome))}</b><div class="dove">${esc(dove)}</div></div>
    <span class="btn primario">▶ Riprendi</span></div>`;
}

const ICONE_SCADENZA = { scritto: "✍️", orale: "🗣️", consegna: "📦", altro: "📌" };
const NOMI_SCADENZA = { scritto: "Scritto", orale: "Orale", consegna: "Consegna", altro: "Scadenza" };
const dataLocale = s => { const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };
function giorniA(s) {  // giorni di calendario da oggi (0 = oggi, negativo = passata)
  const oggi = new Date(); oggi.setHours(0, 0, 0, 0);
  return Math.round((dataLocale(s) - oggi) / 86400000);
}
const scadenzeFuture = ms => ms.flatMap(m => m.scadenze.map(s => ({ ...s, m, giorni: giorniA(s.data) })))
  .filter(s => s.giorni >= 0).sort((a, b) => a.data.localeCompare(b.data) || (a.ora || "").localeCompare(b.ora || ""));
function rigaScadenza(s, { showMateria = true, cosaManca = false } = {}) {
  const g = s.giorni, urg = g <= 3 ? " u-alta" : g <= 14 ? " u-media" : "";
  const data = dataLocale(s.data).toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const pct = s.m.avanzamento != null ? Math.round(s.m.avanzamento) : null;
  const mancanti = s.m.prog ? s.m.prog.argomenti.filter(a => a.stato === "mancante").length : 0;
  const avanz = pct == null ? "" : `<div class="avanz"><div class="mini" title="Programma coperto dagli appunti: ${pct}%"><span class="barra"><i style="width:${pct}%;background:${s.m.color}"></i></span><span class="pct" data-pct="${pct}">${pct}%</span></div>${
    cosaManca && mancanti ? `<button class="cosa-manca" data-avanz="${esc(s.m.path)}" title="Argomenti del programma non ancora trovati negli appunti">Cosa manca (${mancanti})</button>` : ""}</div>`;
  return `<div class="scad${urg}">
    <div class="giorni">${g === 0 ? "<b>Oggi</b>" : `<b>${g}</b><span>${g === 1 ? "giorno" : "giorni"}</span>`}</div>
    <div class="info"><div>${showMateria ? `<span class="dot" style="background:${s.m.color}"></span><b>${esc(s.m.nome)}</b> · ` : ""}${ICONE_SCADENZA[s.tipo]} ${NOMI_SCADENZA[s.tipo]}</div>
      <div class="quando">${esc(data)}${s.ora ? ", ore " + esc(s.ora) : ""}</div>
      ${s.note ? `<div class="nota-scad">${esc(s.note)}</div>` : ""}</div>
    ${avanz}
    <a class="icon-btn scad-azione" href="${esc(linkGoogle(s))}" target="_blank" rel="noopener" data-stop title="Aggiungi a Google Calendar">${ICON_CALENDARIO}</a>
    <button class="icon-btn scad-azione scad-elimina" data-elimina-scadenza data-stop data-materia="${esc(s.m.path)}" data-data="${esc(s.data)}" data-tipo="${esc(s.tipo)}" data-ora="${esc(s.ora || "")}" title="Elimina la scadenza">${ICON_CESTINO}</button>
  </div>`;
}
function sezioneScadenze() {
  const prossime = scadenzeFuture(materie), MAX = 5;
  let corpo;
  const esame = prossime.find(s => s.tipo === "scritto" || s.tipo === "orale");
  if (prossime.length) corpo = prossime.slice(0, MAX).map(s => rigaScadenza(s, { cosaManca: s === esame })).join("") +
    (prossime.length > MAX ? `<div class="scad-vuoto">e altre ${prossime.length - MAX}: le trovi nella pagina di ogni materia</div>` : "");
  else if (materie.some(m => m.scadenze.length)) corpo = `<div class="scad-vuoto">Nessuna scadenza in arrivo 🎉</div>`;
  else corpo = `<div class="scad-vuoto">Nessuna data inserita: aggiungi esami e consegne con <b>+ Aggiungi</b>.</div>`;
  return `<div class="titolo-riga"><h2 class="title">Prossime scadenze</h2><span class="azioni-titolo"><button class="btn" data-esporta-calendario data-stop title="Scarica un file .ics con tutte le scadenze in arrivo, per Google Calendar o il telefono">${ICON_CALENDARIO} Esporta</button>
    <button class="btn" data-aggiungi-scadenza data-stop>${ICON_PIU} Aggiungi</button></span></div>
    <section class="block"><div class="body">${corpo}</div></section>`;
}
// A mezzanotte il conto alla rovescia cambia: si ridisegna la pagina
(function programmaMezzanotte() {
  const ora = new Date(), domani = new Date(ora.getFullYear(), ora.getMonth(), ora.getDate() + 1, 0, 0, 5);
  setTimeout(() => { if (albero) render(); programmaMezzanotte(); }, domani - ora);
})();

function renderHome() {
  const tutti = materie.flatMap(allFiles);
  const byPath = Object.fromEntries(tutti.map(f => [f.path, f]));
  const recenti = getRecenti().map(p => byPath[p]).filter(Boolean);
  const ultimi = [...tutti].filter(f => f.tipo === "word" || f.ext.toLowerCase() === "md").sort((a, b) => b.mtime - a.mtime).slice(0, 6);
  $("#main").innerHTML = `
    <div class="head"><div><div class="crumb">${tutti.length} file in ${materie.length} ${materie.length === 1 ? "materia" : "materie"}</div><h1>Ciao! Cosa studiamo oggi?</h1></div>
      <div class="actions"><button class="btn" data-backup title="Scarica uno zip con tutti i tuoi dati">${ICON_BACKUP} Backup</button><button class="btn" data-apri-dir="">${ICON_FOLDER} Apri cartella dei file</button></div></div>
    ${strisciaEsempio()}
    ${riquadroRiprendi(recenti[0])}
    ${sezioneMaterie()}
    ${sezioneScadenze()}
    ${recenti.length > 1 ? `<h2 class="title" style="margin-top:24px">Aperti di recente</h2><section class="block"><div class="body">${recenti.slice(1).map(f => fileRow(f, { showMateria: true })).join("")}</div></section>` : ""}
    ${ultimi.length ? `<h2 class="title" style="margin-top:24px">Appunti modificati di recente</h2><section class="block"><div class="body">${ultimi.map(f => fileRow(f, { showMateria: true })).join("")}</div></section>` : ""}`;
}
