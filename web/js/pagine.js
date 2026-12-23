// Disegno delle pagine: righe dei file, ricerca, navigazione.

// Sezioni di un Word come pillole: al massimo 4 più "+N"; cercando, prima quelle che contengono il termine
function chips(sezioni, q = "") {
  const MAX = 4, ts = termini(q);
  const prima = ts.length ? sezioni.filter(s => ts.some(t => norm(s).includes(t))) : [];
  const ordinate = [...prima, ...sezioni.filter(s => !prima.includes(s))];
  const vis = ordinate.slice(0, Math.max(MAX, prima.length)), altre = ordinate.slice(vis.length);
  return `<div class="chips">${vis.map(s => `<span class="chip">${highlight(s, q)}</span>`).join("")}${
    altre.length ? `<span class="chip altre" title="${esc(altre.join(" · "))}">+${altre.length}</span>` : ""}</div>`;
}
function fileRow(f, { q = "", showMateria = false, frammenti = [] } = {}) {
  const t = TIPI[f.tipo];
  const m = showMateria ? materiaOf(f.path) : null;
  const word = isDocx(f), pdf = f.tipo === "pdf";
  const leggibile = nelPortale(f);
  const editor = word ? "Apri in Word" : pdf || isPptx(f) ? "Apri con l'app predefinita" : "Apri nell'editor";
  const meta = [m ? m.nome : null, f.ext.toUpperCase(), fmtSize(f.size), "modificato " + fmtDate(f.mtime)].filter(Boolean).join(" · ");
  return `<div class="row" tabindex="0" data-path="${esc(f.path)}" data-nome="${esc(prettify(f.nome))}" title="${leggibile ? "Vedi il contenuto" : "Apri con l'app predefinita"}">
    <div class="ic" style="background:${t.color}">${f.tipo === "codice" ? f.ext.toUpperCase() : t.label}</div>
    <div class="name"><b>${highlight(prettify(f.nome), q)}</b>
      ${f.desc ? `<span class="desc${f.desc_auto ? " auto" : ""}"${f.desc_auto ? ` title="Descrizione generata automaticamente dal codice"` : ""}>${highlight(f.desc, q)}</span>` : ""}
      ${f.sezioni && f.sezioni.length ? chips(f.sezioni, q) : ""}
      ${frammenti.length ? `<span class="snips">${frammenti.map(s => `<span class="snip"${s.pagina ? ` data-pagina="${s.pagina}" title="${pdf ? "Apri il PDF a pagina" : "Apri la slide"} ${s.pagina}"` : ""}>${s.pagina ? `<span class="pag-pdf${pdf ? "" : " slide"}">${pdf ? "p." : "slide"} ${s.pagina}</span> ` : ""}${highlight(s.testo, q)}</span>`).join("")}</span>` : ""}
      <span class="meta">${esc(meta)}</span></div>
    <div class="tools">
      ${f.tipo === "immagine" ? `<a class="icon-btn" href="/file?p=${encodeURIComponent(f.path)}" target="_blank" title="Vedi nel browser" data-stop>${ICON_EYE}</a>` : ""}
      ${f.ext === "c" ? `<button class="icon-btn" data-esegui="${esc(f.path)}" title="Compila ed esegui">${ICON_PLAY}</button>` : ""}
      ${leggibile ? `<button class="icon-btn" data-editor="${esc(f.path)}" title="${editor}">${ICON_EDIT}</button>` : ""}
      <button class="icon-btn" data-rinomina="${esc(f.path)}" title="Rinomina" aria-label="Rinomina">${ICON_RINOMINA}</button>
      <button class="icon-btn" data-mostra="${esc(f.path)}" title="Mostra in Esplora file">${ICON_FOLDER}</button>
    </div>
  </div>`;
}

function renderSection(title, node, icon, path, id = "") {
  const total = allFiles(node).length;
  let body = node.files.map(f => fileRow(f)).join("");
  const subs = (n, prefix) => n.cartelle.map(c => {
    const label = prefix ? prefix + " › " + c.nome : c.nome;
    return `<div class="sub">${esc(label)}</div>` + c.files.map(f => fileRow(f)).join("") + subs(c, label);
  }).join("");
  body += subs(node, "");
  return blocco({ chiave: "closed:" + path, icona: icon, titolo: title, conta: total, corpo: body, attr: id ? ` id="${id}"` : "",
    extra: `<button class="btn" data-apri-dir="${esc(path)}" title="Apri la cartella">${ICON_FOLDER} Cartella</button>` });
}

let ricercaN = 0, ricercaTimer = null;
function renderSearch(q) {
  // subito: nome, percorso, descrizione e sezioni
  const ts = termini(q);
  const tutti = materie.flatMap(allFiles);
  const res = tutti.filter(f => {
    const t = norm([prettify(f.nome), f.path, f.desc || "", ...(f.sezioni || [])].join("\n"));
    return ts.every(x => t.includes(x));
  });
  const lista = (files, extra = {}) => `<section class="block"><div class="body">${files.map(f =>
    fileRow(f, { q, showMateria: true, frammenti: extra[f.path] || [] })).join("")}</div></section>`;
  $("#main").innerHTML = `<div class="head"><div><div class="crumb">Ricerca</div><h1>“${esc(q)}”</h1></div></div>` +
    (res.length ? lista(res) : `<div class="empty" id="nessuno">Nessun file trovato per nome o descrizione</div>`) +
    `<h2 class="title" style="margin-top:24px">Nel testo di appunti e slide</h2><div id="nel-testo"><div class="cerca-stato">Ricerca in corso…</div></div>`;

  // poco dopo: testo completo di appunti e PDF dal server (conta solo l'ultima ricerca)
  const n = ++ricercaN;
  clearTimeout(ricercaTimer);
  ricercaTimer = setTimeout(async () => {
    let risposta;
    try { risposta = await (await fetch("/api/cerca?q=" + encodeURIComponent(q))).json(); }
    catch { risposta = null; }
    if (n !== ricercaN || !$("#nel-testo")) return;
    if (!risposta) { $("#nel-testo").innerHTML = `<div class="cerca-stato">Ricerca nel testo non riuscita</div>`; return; }
    const byPath = Object.fromEntries(tutti.map(f => [f.path, f]));
    const trovati = risposta.risultati.filter(r => byPath[r.path]);  // escluse le materie nascoste
    const frammenti = Object.fromEntries(trovati.map(r => [r.path, r.frammenti.map((testo, i) => ({ testo, pagina: r.pagine && r.pagine[i] }))]));
    const attesa = risposta.pdf_in_preparazione
      ? `<div class="cerca-stato">Sto ancora leggendo ${risposta.pdf_in_preparazione === 1 ? "1 PDF" : risposta.pdf_in_preparazione + " PDF"}: tra poco i risultati delle slide saranno completi.</div>` : "";
    // i file già trovati per nome restano in cima e ricevono i frammenti
    if (res.length) $("#main .block .body").innerHTML = res.map(f => fileRow(f, { q, showMateria: true, frammenti: frammenti[f.path] || [] })).join("");
    const soloTesto = trovati.filter(r => !res.includes(byPath[r.path])).map(r => byPath[r.path]);
    $("#nel-testo").innerHTML = attesa + (soloTesto.length ? lista(soloTesto, frammenti)
      : `<div class="cerca-stato">${trovati.length ? "Nessun altro file contiene il testo cercato" : "Nessun appunto o slide contiene il testo cercato"}</div>`);
  }, 200);
}

// Animazione d'ingresso: solo quando si apre una pagina (avvio o navigazione), non quando la pagina si aggiorna da sola
let nuovaPagina = true;
const riduciMovimento = matchMedia("(prefers-reduced-motion: reduce)");
const morbido = t => 1 - Math.pow(1 - t, 3);
// Percentuale che sale da 0 a fine, insieme all'arco o alla barra
function contaPercentuale(pct, ritardo, durata) {
  const fine = +pct.dataset.pct;
  if (!(fine >= 0)) return;
  const t0 = performance.now() + ritardo;
  pct.textContent = "0%";
  const passo = ora => {
    if (!pct.isConnected) return;
    const t = Math.min(1, Math.max(0, (ora - t0) / durata));
    pct.textContent = Math.round(fine * morbido(t)) + "%";
    if (t < 1) requestAnimationFrame(passo);
  };
  requestAnimationFrame(passo);
  setTimeout(() => { pct.textContent = fine + "%"; }, ritardo + durata + 150);  // valore finale anche se la scheda non disegna frame
}
function animaCerchi() {
  if (riduciMovimento.matches) return;
  $("#main").querySelectorAll(".cerchio").forEach((c, i) => {
    const archi = [...c.querySelectorAll(".arco")], pct = c.querySelector(".pct");
    if (!archi.length) return;
    const ritardo = i * 120;
    archi.forEach((arco, k) => {
      const finale = arco.style.strokeDashoffset;
      arco.style.transition = "none"; arco.style.strokeDashoffset = arco.style.strokeDasharray;  // arco vuoto
      arco.getBoundingClientRect();
      arco.style.transition = ""; arco.style.transitionDelay = (ritardo + k * 150) + "ms"; arco.style.strokeDashoffset = finale;
    });
    if (pct) contaPercentuale(pct, ritardo, 1200);
  });
  $("#main").querySelectorAll(".scad .mini").forEach((m, i) => {
    riempiBarra(m.querySelector(".barra i"), 150 + i * 80);
    contaPercentuale(m.querySelector(".pct"), 150 + i * 80, 1200);
  });
  $("#main").querySelectorAll(".barra-area i").forEach((b, i) => riempiBarra(b, 200 + i * 70));
}
function riempiBarra(barra, ritardo) {  // da vuota alla sua larghezza
  const finale = barra.style.width;
  barra.style.transition = "none"; barra.style.width = "0";
  barra.getBoundingClientRect();
  barra.style.transition = ""; barra.style.transitionDelay = ritardo + "ms"; barra.style.width = finale;
}
function render() {
  const entra = nuovaPagina; nuovaPagina = false;
  try { renderPagina(); } finally {
    if (entra) {
      const main = $("#main");
      main.classList.remove("entra"); void main.offsetWidth;
      if (!riduciMovimento.matches) {
        main.classList.add("entra");
        clearTimeout(render.t); render.t = setTimeout(() => main.classList.remove("entra"), 700);  // gli aggiornamenti successivi non ripetono l'ingresso
      }
      animaCerchi();
    }
  }
}
function renderPagina() {
  renderNav();
  const q = $("#q").value.trim();
  if (q) return renderSearch(q);
  const m = tutteMaterie.find(m => m.path === current);
  current === "libretto" ? renderLibretto() : m ? renderMateria(m) : renderHome();
  if (avvisi.length) $("#main").insertAdjacentHTML("afterbegin",
    `<div class="avvisi"><strong>⚠️ Problemi nei file di configurazione del portale</strong><ul>${avvisi.map(a => `<li>${esc(a)}</li>`).join("")}</ul></div>`);
}

function go(path) {
  if (current === "libretto" && path !== "libretto") azzeraSimulazione();
  sezioneScelta = null;
  current = path; $("#q").value = ""; nuovaPagina = true; chiudiMenu();
  location.hash = path === "home" ? "" : encodeURIComponent(path);
  render(); $("#pagina").scrollTop = 0;
}
