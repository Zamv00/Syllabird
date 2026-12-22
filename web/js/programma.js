// Programma di una materia: avanzamento per aree a tendina, preparazione e riquadro «Da ripassare».

const LIVELLI = { ripassare: { nome: "Da ripassare", ic: "🔁", punti: 1 / 3 }, ok: { nome: "Ok", ic: "👍", punti: 2 / 3 }, sicuro: { nome: "Sicuro", ic: "✅", punti: 1 } };
const livello = (m, a) => (m.prep[a.nome] || {}).livello || "";
// Sugli argomenti non esclusi: sicuro = 1, ok = 2/3, da ripassare = 1/3, non valutato = 0
function preparazione(m) {
  if (!m.prog) return null;
  const args = m.prog.argomenti.filter(a => a.stato !== "ignora");
  const somma = args.reduce((t, a) => t + (LIVELLI[livello(m, a)] ? LIVELLI[livello(m, a)].punti : 0), 0);
  return {
    percentuale: args.length ? 100 * somma / args.length : 0,
    valutati: args.filter(a => livello(m, a)).length, totale: args.length,
    ripassare: args.filter(a => livello(m, a) === "ripassare"),
    nonValutati: args.filter(a => !livello(m, a) && (a.stato === "coperto" || a.stato === "fatto")),
  };
}

const SIMBOLI = { coperto: "✓", fatto: "✓", mancante: "✗", ignora: "-" };
const TITOLI = { coperto: "Trovato negli appunti o nel codice", fatto: "Segnato come fatto a mano", mancante: "Non ancora trovato", ignora: "Escluso dal calcolo" };
const FILTRI = {
  tutti: { nome: "Tutti", ok: () => true },
  mancanti: { nome: "Mancanti", ok: (m, a) => a.stato === "mancante" },
  ripassare: { nome: "Da ripassare", ok: (m, a) => livello(m, a) === "ripassare" },
  nonvalutati: { nome: "Non valutati", ok: (m, a) => !livello(m, a) && a.stato !== "ignora" },
};
const filtroProgramma = {};  // per materia, finché la pagina resta aperta
const chiaveArea = (path, area) => `aperta:area:${path}:${area}`;

// Pulsante della preparazione: apre il menu (menuLivello) invece di una select
function pulsanteLivello(m, a) {
  const v = livello(m, a), l = a.stato !== "ignora" && LIVELLI[v];
  const testo = a.stato === "ignora" ? "Escluso" : l ? `${l.ic} ${l.nome}` : "Valuta";
  return `<button class="livello ${l ? "l-" + v : a.stato === "ignora" ? "escluso" : "vuoto"}" data-livello-arg="${esc(a.nome)}" data-materia="${esc(m.path)}"
    aria-haspopup="menu" aria-expanded="false" title="Preparazione e calcolo dell'avanzamento">${testo}<span class="freccia">▾</span></button>`;
}
function rigaArgomento(m, a, sotto = null) {
  const file = a.file.length && a.stato !== "ignora"
    ? `${a.stato === "mancante" ? "solo accennato in: " : ""}${a.file.slice(0, 3).map(f => `<a data-file="${esc(f)}">${esc(prettify(f.split("/").pop()))}</a>`).join(", ")}${a.file.length > 3 ? " …" : ""}` : "";
  const nota = a.stato === "fatto" ? " <small>(segnato)</small>" : a.stato === "ignora" ? " <small>(escluso)</small>" : "";
  const riga2 = sotto != null ? esc(sotto) : file;
  return `<div class="arg ${a.stato}" title="${TITOLI[a.stato]}"><span class="s">${SIMBOLI[a.stato]}</span>
    <span class="t">${esc(a.nome)}${nota}${riga2 ? `<span class="files">${riga2}</span>` : ""}</span>${pulsanteLivello(m, a)}</div>`;
}

function bloccoAvanzamento(m) {
  const p = m.prog;
  const modifica = testo => `<button class="btn" data-modifica-programma="${esc(m.path)}" data-stop title="Aree, argomenti e parole da cercare">${testo}</button>`;
  if (!p) return blocco({ chiave: "closed:avanzamento:" + m.path, icona: "📈", titolo: "Avanzamento del programma", attr: ' id="avanzamento"', corpo: `<div class="empty">
      <p>Scrivi gli argomenti del corso: il portale li cerca negli appunti e mostra a che punto sei.</p>${modifica(`${ICON_PIU} Crea il programma`)}</div>` });
  const filtro = filtroProgramma[m.path] || "tutti", passa = a => FILTRI[filtro].ok(m, a);
  const aree = [];
  let chiuse = 0;
  p.argomenti.forEach(a => { let g = aree.find(x => x.nome === a.area); if (!g) aree.push(g = { nome: a.area || "", arg: [] }); g.arg.push(a); });
  const html = aree.map(g => {
    const visibili = g.arg.filter(passa);
    if (!visibili.length) return "";
    const contati = g.arg.filter(a => a.stato !== "ignora"), ok = contati.filter(a => a.stato !== "mancante").length;
    const aperta = filtro !== "tutti" || localStorage.getItem(chiaveArea(m.path, g.nome)) === "1";
    if (!aperta) chiuse++;
    const riepilogo = Object.entries(LIVELLI).map(([k, l]) => {
      const n = contati.filter(a => livello(m, a) === k).length;
      return n ? `<span class="l-${k}" title="${l.nome}: ${n}">${l.ic} ${n}</span>` : "";
    }).join("");
    return `<div class="prog-area${aperta ? " aperta" : ""}" data-area="${esc(g.nome)}" data-materia="${esc(m.path)}">
      <button class="area-testa" aria-expanded="${aperta}">${CHEV}<b>${esc(g.nome || "Altro")}</b><span class="riepilogo">${riepilogo}</span>
        <span class="barra-area" title="${ok} di ${contati.length} argomenti trovati"><i style="width:${contati.length ? 100 * ok / contati.length : 0}%;background:${m.color}"></i></span><span class="conta">${ok}/${contati.length}</span></button>
      <div class="area-corpo">${visibili.map(a => rigaArgomento(m, a)).join("")}</div></div>`;
  }).join("");
  const filtri = Object.entries(FILTRI).map(([k, f]) => {
    const n = p.argomenti.filter(a => f.ok(m, a)).length;
    return `<button class="chip-filtro" data-filtro-prog="${k}" aria-pressed="${k === filtro}">${f.nome}<small>${n}</small></button>`;
  }).join("");
  const pr = preparazione(m);
  return blocco({ chiave: "closed:avanzamento:" + m.path, icona: "📈", titolo: "Avanzamento del programma",
    conta: Math.round(p.percentuale) + "%", extra: `<span class="azioni-titolo">${modifica(`${ICON_EDIT} Modifica`)}</span>`, attr: ' id="avanzamento"', corpo: `<div class="prog-testa">${cerchio(m)}<div>
      <p><b>${p.coperti} di ${p.totale} argomenti</b> del programma trovati negli appunti${m.files.some(f => f.tipo === "codice") || m.cartelle.length ? " e nel codice" : ""}.</p>
      ${p.fonti ? `<p class="muted">Programma: ${esc(p.fonti)}</p>` : ""}
      <p class="prep" style="--c:${m.color}"><span class="pallino-prep"></span>Preparazione <b>${Math.round(pr.percentuale)}%</b> · ${pr.valutati} di ${pr.totale} argomenti valutati (anello interno)</p>
      <p class="muted">Dal menu accanto a ogni argomento: quanto sei preparato, oppure segnalo come fatto o escludilo dal calcolo.</p></div></div>
      <div class="prog-barra" data-materia="${esc(m.path)}">${filtri}<button class="link-aree" data-espandi-aree>${filtro === "tutti" ? (chiuse ? "Espandi tutto" : "Comprimi tutto") : ""}</button></div>
      <div class="prog-aree">${html || `<div class="vuoto-filtro">Nessun argomento ${FILTRI[filtro].nome.toLowerCase()}.</div>`}</div>` });
}

function bloccoRipasso(m) {
  const pr = preparazione(m);
  if (!pr) return "";
  const riga = a => rigaArgomento(m, a, a.area || "");
  return blocco({ chiave: "closed:ripasso:" + m.path, icona: "🔁", titolo: "Da ripassare", conta: pr.ripassare.length, classe: "ripasso", corpo: `
      ${pr.ripassare.length ? pr.ripassare.map(riga).join("") : `<div class="vuoto">Nessun argomento segnato da ripassare.</div>`}
      ${pr.nonValutati.length ? `<h4>Negli appunti ma non ancora valutati (${pr.nonValutati.length})</h4>${pr.nonValutati.slice(0, 6).map(riga).join("")}
        ${pr.nonValutati.length > 6 ? `<details class="altri"><summary>Mostra gli altri ${pr.nonValutati.length - 6}</summary>${pr.nonValutati.slice(6).map(riga).join("")}</details>` : ""}` : ""}` });
}

// Aree: aperte e chiuse senza ridisegnare la pagina; lo stato resta in localStorage
function apriArea(area, aperta) {
  area.classList.toggle("aperta", aperta);
  area.querySelector(".area-testa").setAttribute("aria-expanded", aperta);
  const k = chiaveArea(area.dataset.materia, area.dataset.area);
  aperta ? localStorage.setItem(k, "1") : localStorage.removeItem(k);
}
function aggiornaEspandi() {
  const b = $("#main [data-espandi-aree]");
  if (b && b.textContent) b.textContent = document.querySelector("#main .prog-area:not(.aperta)") ? "Espandi tutto" : "Comprimi tutto";
}

// Menu della preparazione: livello e correzione del calcolo
let menuAperto = null;  // il pulsante che l'ha aperto
const menu = document.body.appendChild(Object.assign(document.createElement("div"), { className: "menu-livello", role: "menu", hidden: true }));
function apriMenuLivello(b) {
  if (menuAperto === b) return chiudiMenuLivello();
  chiudiMenuLivello();
  const m = trovaMateria(b.dataset.materia), a = m && m.prog.argomenti.find(x => x.nome === b.dataset.livelloArg);
  if (!a) return;
  const v = livello(m, a), voce = (valore, testo, scelto = false) =>
    `<button role="menuitemradio" aria-checked="${scelto}" data-valore="${valore}">${testo}</button>`;
  let html = "";
  if (a.stato !== "ignora") html += `<div class="gruppo">Preparazione</div>` + Object.entries(LIVELLI).map(([k, l]) => voce(k, `${l.ic} ${l.nome}`, k === v)).join("") +
    (v ? voce("", "Togli valutazione") : "");
  html += `<div class="gruppo">Avanzamento</div>` + (a.stato === "fatto" || a.stato === "ignora" ? voce("stato:", "↺ Calcolo automatico")
    : (a.stato === "mancante" ? voce("stato:fatto", "✓ Segna come fatto") : "") + voce("stato:ignora", "⊘ Escludi dal calcolo"));
  menu.innerHTML = html; menu.hidden = false;
  menuAperto = b; b.setAttribute("aria-expanded", "true");
  const r = b.getBoundingClientRect(), h = menu.offsetHeight, w = menu.offsetWidth;
  menu.style.left = Math.max(8, Math.min(r.right - w, innerWidth - w - 8)) + "px";
  menu.style.top = (r.bottom + 4 + h > innerHeight && r.top - 4 - h > 0 ? r.top - 4 - h : r.bottom + 4) + "px";
  (menu.querySelector('[aria-checked="true"]') || menu.querySelector("button")).focus();
}
function chiudiMenuLivello(rimettiFuoco = false) {
  if (!menuAperto) return false;
  menu.hidden = true; menuAperto.setAttribute("aria-expanded", "false");
  if (rimettiFuoco && menuAperto.isConnected) menuAperto.focus();
  menuAperto = null;
  return true;
}
menu.addEventListener("click", e => {
  const v = e.target.closest("[data-valore]");
  if (!v) return;
  const b = menuAperto;
  chiudiMenuLivello();
  scegliLivello(b.dataset.materia, b.dataset.livelloArg, v.dataset.valore);
});
menu.addEventListener("keydown", e => {
  const voci = [...menu.querySelectorAll("button")], i = voci.indexOf(document.activeElement);
  e.stopPropagation();  // le frecce e Esc qui non devono muovere la pagina né chiudere il visualizzatore
  if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); voci[(i + (e.key === "ArrowDown" ? 1 : -1) + voci.length) % voci.length].focus(); }
  else if (e.key === "Escape") { e.preventDefault(); chiudiMenuLivello(true); }
  else if (e.key === "Tab") chiudiMenuLivello();
});
document.addEventListener("click", e => { if (menuAperto && !menu.contains(e.target) && e.target.closest("[data-livello-arg]") !== menuAperto) chiudiMenuLivello(); });
$("#pagina").addEventListener("scroll", () => chiudiMenuLivello(), { passive: true });
addEventListener("resize", () => chiudiMenuLivello());

async function scegliLivello(materia, nome, valore) {
  const m = trovaMateria(materia);
  if (valore.startsWith("stato:")) return cambiaStatoArgomento(materia, nome, valore.slice(6) || null);
  const d = await postJSON("/api/studio/livello", { materia, argomento: nome, livello: valore || null });
  if (d.ok && m) m.prep = d.preparazione || {};
  render();
  if (d.ok) toast(valore ? `"${nome}": ${LIVELLI[valore].nome.toLowerCase()}` : `"${nome}": valutazione tolta`);
}
async function cambiaStatoArgomento(materia, nome, stato) {
  const d = await postJSON("/api/programma/stato", { materia, argomento: nome, stato });
  if (!d.ok) return render();
  const m = trovaMateria(materia);
  if (m && d.avanzamento) { m.prog = d.avanzamento; m.avanzamento = d.avanzamento.percentuale; }
  render();
  toast(stato === "fatto" ? `"${nome}" segnato come fatto` : stato === "ignora" ? `"${nome}" escluso dal calcolo` : `"${nome}": calcolo automatico`);
}

$("#main").addEventListener("click", e => {
  const testa = e.target.closest(".area-testa"), filtro = e.target.closest("[data-filtro-prog]"), liv = e.target.closest("[data-livello-arg]");
  if (liv) apriMenuLivello(liv);
  else if (testa) { const area = testa.parentElement; apriArea(area, !area.classList.contains("aperta")); aggiornaEspandi(); }
  else if (filtro) { filtroProgramma[filtro.parentElement.dataset.materia] = filtro.dataset.filtroProg; render(); }
  else if (e.target.closest("[data-espandi-aree]")) {
    const aree = [...document.querySelectorAll("#main .prog-area")], apri = aree.some(a => !a.classList.contains("aperta"));
    aree.forEach(a => apriArea(a, apri)); aggiornaEspandi();
  }
});
