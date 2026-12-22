// Pagina di una materia: intestazione, scadenze, note, programma (programma.js) e file.

function cerchio(m, cls = "") {
  const pct = m.prog ? m.prog.percentuale : 0, r = 42, c = 2 * Math.PI * r;
  return `<div class="cerchio ${cls}"><svg viewBox="0 0 100 100" aria-hidden="true">
      <circle class="traccia" cx="50" cy="50" r="${r}"/>
      ${m.prog ? `<circle class="arco" cx="50" cy="50" r="${r}" transform="rotate(-90 50 50)" style="stroke:${m.color};stroke-dasharray:${c.toFixed(2)};stroke-dashoffset:${(c * (1 - pct / 100)).toFixed(2)}"/>` : ""}
      ${m.prog ? (() => {  // anello interno: preparazione
        const ri = 31, ci = 2 * Math.PI * ri, pp = preparazione(m).percentuale;
        return `<circle class="traccia int" cx="50" cy="50" r="${ri}"/><circle class="arco int" cx="50" cy="50" r="${ri}" transform="rotate(-90 50 50)" style="stroke:${m.color};stroke-dasharray:${ci.toFixed(2)};stroke-dashoffset:${(ci * (1 - pp / 100)).toFixed(2)}"/>`;
      })() : ""}
    </svg><div class="pct"${m.prog ? ` data-pct="${Math.round(pct)}"` : ""}>${m.prog ? Math.round(pct) + "%" : "-"}</div></div>`;
}

function renderMateria(m) {
  const info = [...infoMateria(m), esitoMateria(m)].filter(Boolean);
  // sezioni di file e repository, con la barra che porta a ciascuna
  const sezioni = [...(m.files.length ? [{ nome: "Appunti", nodo: { files: m.files, cartelle: [] }, path: m.path }] : []),
    ...m.cartelle.map(c => ({ nome: c.nome, nodo: c, path: c.path }))].map((s, i) => ({ ...s, id: "sez-" + i }));
  const voci = [{ id: "", nome: "Panoramica" }, ...(m.prog ? [{ id: "avanzamento", nome: "Programma" }] : []),
    ...sezioni.map(s => ({ id: s.id, nome: s.nome, conta: allFiles(s.nodo).length })),
    ...m.repo.map((r, i) => ({ id: "sez-repo-" + i, nome: r.split("/")[1] }))];
  let html = `<div class="head"><div><div class="crumb">${esc(etichettaAnno(m.anno))} › ${esc(etichettaSemestre(m.semestre))}${m.nascosta ? " · nascosta" : ""}${info.length ? " · " + esc(info.join(" · ")) : ""}</div><h1>${esc(m.nome)}</h1></div>
    <div class="actions"><button class="btn con-pallino" data-apri-note="${esc(m.path)}" title="Note della materia: dubbi, esercizi da rifare, cose da ripassare">📝 Note${pallinoNote(m.path)}</button>
      <button class="btn" data-modifica-materia="${esc(m.path)}" title="Nome, anno, semestre, CFU, docente, colore">${ICON_EDIT} Modifica</button>
      <button class="btn" data-nuovo-appunto="${esc(m.path)}" title="Nuovo appunto in Markdown, scritto nel portale">${ICON_PIU} Nuovo appunto</button>
      <button class="btn" data-importa="${esc(m.path)}" title="Importa appunti, slide o codice (anche trascinandoli sulla pagina)" aria-label="Importa file">${ICON_IMPORTA}</button>
      <button class="btn" data-elimina-materia="${esc(m.path)}" title="Elimina la materia" aria-label="Elimina la materia">${ICON_CESTINO}</button>
      <button class="btn" data-apri-dir="${esc(m.path)}" title="Apri la cartella in Esplora file" aria-label="Apri cartella">${ICON_FOLDER}</button></div></div>${m.path === albero.esempio ? strisciaEsempio() : ""}`;
  if (voci.length > 2) html += barraSezioni(voci);
  const prossime = scadenzeFuture([m]), passate = m.scadenze.length - prossime.length;
  html += blocco({ chiave: "closed:scadenze:" + m.path, icona: "🎯", titolo: "Esami e scadenze", conta: prossime.length,
    extra: `<span class="azioni-titolo">${prossime.length ? `<button class="btn" data-esporta-calendario="${esc(m.path)}" data-stop title="Scarica un file .ics con le scadenze in arrivo di questa materia">${ICON_CALENDARIO} Esporta</button>` : ""}
      <button class="btn" data-aggiungi-scadenza="${esc(m.path)}" data-stop>${ICON_PIU} Aggiungi</button></span>`, corpo:
    (prossime.map(s => rigaScadenza(s, { showMateria: false })).join("") || `<div class="scad-vuoto">Nessuna scadenza in arrivo</div>`) +
    (passate ? `<div class="scad-vuoto">${passate === 1 ? "1 scadenza passata" : passate + " scadenze passate"}</div>` : "") });
  html += bloccoAvanzamento(m) + bloccoRipasso(m);
  sezioni.forEach(s => html += renderSection(s.nome, s.nodo, SECTION_ICONS[s.nome.toLowerCase()] || (s.nome === "Appunti" ? "📝" : "📁"), s.path, s.id));
  if (!sezioni.length) html += `<div class="empty">Nessun file</div>`;
  html += m.repo.map((r, i) => bloccoRepo(m, r, "sez-repo-" + i)).join("");
  $("#main").innerHTML = html;
  document.querySelectorAll("#main section[data-repo]").forEach(riempiRepo);
  aggiornaSezioneAttiva();
}
