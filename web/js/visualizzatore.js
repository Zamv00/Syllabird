// Visualizzatore di codice e testo, con Compila ed esegui per i file C.
const KW_C = new Set(("auto break case const continue default do else enum extern for goto if inline register restrict return " +
  "sizeof static struct switch typedef union volatile while NULL true false class public private protected new delete this " +
  "namespace using template typename try catch throw import package extends implements interface function var let of in " +
  "instanceof typeof await async yield export from").split(" "));
const TY_C = new Set(("void char short int long float double signed unsigned bool _Bool size_t FILE String boolean byte " +
  "string uint8_t int8_t uint16_t int16_t uint32_t int32_t uint64_t int64_t").split(" "));
const KW_PY = new Set(("and as assert async await break class continue def del elif else except finally for from global if " +
  "import in is lambda nonlocal not or pass raise return try while with yield None True False self").split(" "));
const LINGUA = { c: "c", h: "c", cpp: "c", java: "c", js: "c", py: "py" };

// Un'unica regex con un gruppo per tipo di token; l'ordine conta (commenti e stringhe prima di tutto)
const RE_C = /(\/\*[\s\S]*?(?:\*\/|$)|\/\/[^\n]*)|("(?:\\[\s\S]|[^"\\\n])*"?|'(?:\\[\s\S]|[^'\\\n])*'?)|(^[ \t]*#[ \t]*\w+(?:[ \t]*<[^>\n]*>)?)|(\b(?:0[xX][\da-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)[uUlLfF]*\b)|([A-Za-z_]\w*)(?=(\s*\()?)/gm;
const RE_PY = /(#[^\n]*)|("""[\s\S]*?(?:"""|$)|'\'\'[\s\S]*?(?:'\'\'|$)|"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?)|(^[ \t]*@\w+)|(\b\d+\.?\d*(?:[eE][+-]?\d+)?\b)|([A-Za-z_]\w*)(?=(\s*\()?)/gm;

function colora(testo, lingua) {
  if (!lingua) return esc(testo);
  const re = lingua === "py" ? RE_PY : RE_C, kw = lingua === "py" ? KW_PY : KW_C;
  let out = "", ultimo = 0, m;
  re.lastIndex = 0;
  while ((m = re.exec(testo))) {
    if (m[0] === "") { re.lastIndex++; continue; }
    out += esc(testo.slice(ultimo, m.index));
    let cls = m[1] ? "com" : m[2] ? "str" : m[3] ? "pre" : m[4] ? "num" : null;
    if (m[5]) cls = kw.has(m[5]) ? "kw" : (lingua !== "py" && TY_C.has(m[5])) ? "ty" : m[6] !== undefined ? "fn" : null;
    if (cls === "pre" && /<[^>]*>$/.test(m[0])) {  // #include <stdio.h>: direttiva + file come stringa
      const i = m[0].indexOf("<");
      out += `<span class="tk-pre">${esc(m[0].slice(0, i))}</span><span class="tk-str">${esc(m[0].slice(i))}</span>`;
    } else {
      out += cls ? `<span class="tk-${cls}">${esc(m[0])}</span>` : esc(m[0]);
    }
    ultimo = m.index + m[0].length;
  }
  return out + esc(testo.slice(ultimo));
}

let vFile = null, vTesto = "", vRighe = 0, vPrimaFocus = null;
function modoViewer(modo) {  // "codice", "word", "slide", "pdf" o "md"
  const word = modo === "word" || modo === "slide", pdf = modo === "pdf", md = modo === "md";
  $("#v-md").hidden = !md;
  ["md-modo", "elimina"].forEach(v => $(`#viewer [data-v=${v}]`).hidden = !md);
  // con un appunto aperto anche Ctrl+P del browser stampa solo l'appunto (vedi @media print)
  $("#viewer [data-v=stampa]").hidden = !(modo === "word" || md);
  document.documentElement.classList.toggle("stampa-appunto", modo === "word" || md);
  $("#v-code").hidden = modo !== "codice"; $("#v-doc").hidden = !word; $("#v-cerca").hidden = !word; $("#v-riga").hidden = true;
  $("#v-pdf").hidden = !pdf; if (!pdf) $("#v-pdf").src = "about:blank";
  $("#v-q").value = ""; $("#v-qn").textContent = ""; dqMarks = []; dqCur = -1;
  $("#viewer [data-v=copia]").hidden = modo !== "codice";
  ["mostra", "rinomina"].forEach(v => $(`#viewer [data-v=${v}]`).hidden = false);
  $("#viewer [data-v=editor]").textContent = modo === "word" ? "📝 Apri in Word" : pdf || modo === "slide" ? "📄 Apri con l'app" : "✏️ Apri nell'editor";
}
// file: un file che non è nella repo, con remoto = { repo, percorso, url } (vedi github.js)
async function apriViewer(path, { riga = null, mantieniOutput = false, q = "", frammento = "", file = null, pagina = null } = {}) {
  if (appuntoDaSalvare(appunto)) return dopoIlSalvataggio(() => apriViewer(path, { riga, mantieniOutput, q, frammento, file, pagina }));
  const f = file ? { ...file, path } : trovaFile(path) || { path, nome: path.split("/").pop().replace(/\.[^.]+$/, ""), ext: path.split(".").pop(), tipo: "codice" };
  vFile = f; vTesto = ""; vRighe = 0;
  if (!f.remoto) addRecente(path);
  const modo = isDocx(f) ? "word" : isPptx(f) && !f.remoto ? "slide" : f.tipo === "pdf" ? "pdf" : f.ext.toLowerCase() === "md" ? "md" : "codice";
  if (appunto && appunto.path !== path) chiudiAppunto();
  modoViewer(modo);
  const m = f.remoto ? null : materiaOf(path), cartella = f.remoto ? [f.remoto.repo, ...f.remoto.percorso.split("/").slice(0, -1)] : path.split("/").slice(0, -1);
  $("#v-ic").style.background = TIPI[f.tipo].color;
  $("#v-ic").textContent = f.ext.toUpperCase();
  $("#v-crumb").textContent = (m ? [m.nome, ...cartella.slice(m.path.split("/").length)] : cartella).join(" › ");
  $("#v-nome").textContent = prettify(f.nome) + "." + f.ext;
  $("#v-stampa h1").textContent = prettify(f.nome);
  $("#v-stampa p").textContent = m ? m.nome : cartella[0];
  $("#v-desc").textContent = f.desc || ""; $("#v-desc").className = "desc" + (f.desc_auto ? " auto" : "");
  $("#v-meta").textContent = ""; $("#v-warn").hidden = true;
  $("#viewer [data-v=esegui]").hidden = f.ext.toLowerCase() !== "c" || !!f.remoto;
  aggiornaPulsantiAI(); pulsanteNoteViewer();
  $("#viewer [data-v=converti]").hidden = !(modo === "word" && !f.remoto);
  if (f.remoto) {  // file di GitHub: solo lettura
    $("#viewer [data-v=editor]").textContent = "↗ Apri su GitHub";
    ["mostra", "md-modo", "rinomina", "elimina"].forEach(v => $(`#viewer [data-v=${v}]`).hidden = true);
  }
  if (!mantieniOutput) { $("#v-out").hidden = true; $("#v-out").innerHTML = ""; }
  $("#v-code").innerHTML = `<div class="vmsg">Caricamento…</div>`;
  vPrimaFocus = document.activeElement;
  $("#viewer").classList.add("open"); $("#viewer").setAttribute("aria-hidden", "false");
  $("#viewer [data-v=chiudi]").focus();
  if (modo === "word") return apriDocx(f, q, frammento);
  if (modo === "slide") return apriPptx(f, q, frammento, pagina);
  if (modo === "md") return apriAppunto(f);
  if (modo === "pdf") {  // il visualizzatore PDF del browser
    // a una pagina precisa dalla ricerca (#page vale in tutti i browser, #search evidenzia la parola in Firefox)
    $("#v-pdf").src = "/file?p=" + encodeURIComponent(path) + (pagina ? `#page=${pagina}${q ? "&search=" + encodeURIComponent(q) : ""}` : "");
    $("#v-meta").textContent = [f.size != null ? fmtSize(f.size) : null, f.mtime ? "modificato " + fmtDate(f.mtime) : null].filter(Boolean).join(" · ");
    return;
  }
  try {
    const d = await leggiTesto(f);
    if (vFile !== f) return;  // nel frattempo è stato aperto un altro file
    vTesto = d.testo;
    const righe = vRighe = d.testo.replace(/\n$/, "").split("\n").length;
    $("#v-meta").textContent = [`${righe} righe`, f.size != null ? fmtSize(f.size) : null, d.codifica, f.mtime ? "modificato " + fmtDate(f.mtime) : null].filter(Boolean).join(" · ");
    if (d.troncato) { $("#v-warn").textContent = "File molto grande: viene mostrato solo l'inizio. Aprilo nell'editor per vederlo tutto."; $("#v-warn").hidden = false; }
    const nums = Array.from({ length: righe }, (_, i) => i + 1).join("\n");
    $("#v-code").innerHTML = d.testo.trim() === ""
      ? `<div class="vmsg">Il file è vuoto</div>`
      : `<pre class="gutter" aria-hidden="true">${nums}</pre><pre class="src">${colora(d.testo.replace(/\n$/, ""), LINGUA[f.ext.toLowerCase()])}</pre>`;
    $("#v-code").scrollTop = 0; $("#v-code").scrollLeft = 0;
    if (riga) vaiARiga(riga);
  } catch (e) {
    $("#v-code").innerHTML = `<div class="vmsg">Impossibile leggere il file: ${esc(e.message)}</div>`;
  }
}
function vaiARiga(n) {
  const code = $("#v-code"), src = code.querySelector(".src");
  if (!src) return;
  const lh = parseFloat(getComputedStyle(src).lineHeight), top = parseFloat(getComputedStyle(src).paddingTop);
  code.querySelector(".riga-sel")?.remove();
  const sel = document.createElement("div"); sel.className = "riga-sel";
  sel.style.top = (top + (n - 1) * lh) + "px"; sel.style.height = lh + "px";
  sel.style.width = Math.max(code.scrollWidth, code.clientWidth) + "px";
  code.appendChild(sel);
  code.scrollTop = Math.max(0, top + (n - 1) * lh - code.clientHeight / 3);
}

// Ctrl+G: vai alla riga (solo codice e testo)
function chiediRiga() {
  if (!vRighe) return;
  $("#v-riga").hidden = false; $("#v-rmax").textContent = `di ${vRighe}`;
  $("#v-rn").max = vRighe; $("#v-rn").focus(); $("#v-rn").select();
}
$("#v-rn").addEventListener("keydown", e => {
  if (e.key === "Enter") {
    e.preventDefault();
    const n = Math.round(+$("#v-rn").value);
    if (!(n >= 1 && n <= vRighe)) { toast(`Riga non valida: scegli un numero da 1 a ${vRighe}`, true); return; }
    vaiARiga(n); $("#v-riga").hidden = true; $("#v-code").focus();
  }
  if (e.key === "Escape") { e.stopPropagation(); $("#v-riga").hidden = true; $("#v-code").focus(); }
});

// Output di gcc: righe "file.c:12:5: error: ..." con il riferimento cliccabile
function formattaOutputGcc(testo) {
  return testo.split("\n").map(riga => {
    const cls = /\b(error|errore|undefined reference)\b/i.test(riga) ? "l-err" : /\b(warning|avviso)\b/i.test(riga) ? "l-warn" : "";
    const m = riga.match(/^((?:[A-Za-z]:)?[^:\n]+\.[ch]):(\d+)(?::(\d+))?:/);
    const html = m ? `<a class="err-link" data-file="${esc(m[1])}" data-riga="${m[2]}">${esc(m[0])}</a>${esc(riga.slice(m[0].length))}` : esc(riga);
    return cls ? `<span class="${cls}">${html}</span>` : html;
  }).join("\n");
}

let inEsecuzione = false;
async function esegui() {
  if (!vFile || inEsecuzione || vFile.ext.toLowerCase() !== "c") return;
  const f = vFile, btn = $("#viewer [data-v=esegui]"), out = $("#v-out");
  inEsecuzione = true; btn.disabled = true; btn.textContent = "⏳ Compilazione…";
  out.hidden = false; out.innerHTML = `<div class="stato">Compilazione di ${esc(f.nome)}.c con gcc…</div>`;
  let d;
  try {
    const r = await fetch("/api/esegui", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path: f.path }) });
    d = await r.json();
  } catch (e) { d = { ok: false, errore: "Il portale non risponde: " + e.message }; }
  inEsecuzione = false; btn.disabled = false; btn.textContent = "▶ Compila ed esegui";
  if (vFile !== f) return;
  const chiudi = `<button class="icon-btn" data-v="chiudi-output" title="Nascondi">✕</button>`;
  const progetto = d.sorgenti && d.sorgenti.length > 1 ? ` (insieme a ${esc(d.sorgenti.slice(1).join(", "))})` : "";
  const warning = d.output ? (d.output.match(/\bwarning\b/gi) || []).length : 0;
  let html;
  if (d.ok) {
    html = `<div class="stato ok">✓ Compilato${progetto}: il programma è aperto in una nuova finestra del terminale${warning ? ` · ${warning} warning` : ""}${chiudi}</div>`;
    toast(`${f.nome}.c avviato in una nuova finestra`);
  } else {
    html = `<div class="stato ko">✗ ${esc(d.errore || "Errore")}${progetto}${chiudi}</div>`;
    if (d.aiuto || (d.esegui_invece || []).length) html += `<div class="aiuto">${esc(d.aiuto || "")}<br>${(d.esegui_invece || []).map(p =>
      `<button class="btn" data-v="esegui-altro" data-path="${esc(p)}">▶ ${esc(p.split("/").pop())}</button>`).join("")}</div>`;
  }
  if (d.output) html += `<pre>${formattaOutputGcc(d.output)}</pre>`;
  out.innerHTML = html;
  const primo = out.querySelector(".l-err a.err-link, a.err-link");
  if (!d.ok && primo && primo.dataset.file.split(/[\\/]/).pop() === f.nome + "." + f.ext) vaiARiga(+primo.dataset.riga);
}

// Testo di un file della repo, oppure di un repository GitHub
async function leggiTesto(f) {
  if (f.remoto) return testoRepo(f.remoto.repo, f.remoto.percorso);
  const r = await fetch("/api/testo?p=" + encodeURIComponent(f.path));
  const d = await r.json();
  if (!r.ok) throw new Error(d.errore || "errore");
  return d;
}
function chiudiViewer() {
  if (!$("#viewer").classList.contains("open")) return false;
  if (appuntoDaSalvare(appunto)) { dopoIlSalvataggio(chiudiViewer); return true; }
  $("#viewer").classList.remove("open"); $("#viewer").setAttribute("aria-hidden", "true");
  vFile = null; vRighe = 0; $("#v-pdf").src = "about:blank";
  document.documentElement.classList.remove("stampa-appunto");
  chiudiAppunto();
  if ($("#viewer").contains(document.activeElement)) document.activeElement.blur();  // niente focus nascosto: le scorciatoie tornano attive
  if (vPrimaFocus && document.contains(vPrimaFocus)) vPrimaFocus.focus();
  return true;
}
async function copia(testo) {
  try { await navigator.clipboard.writeText(testo); }
  catch {
    const t = document.createElement("textarea"); t.value = testo; document.body.appendChild(t);
    t.select(); document.execCommand("copy"); t.remove();
  }
  toast("Codice copiato negli appunti");
}
$("#viewer").addEventListener("click", e => {
  if (e.target.id === "viewer") return chiudiViewer();
  const link = e.target.closest("a.err-link");
  if (link && vFile) {
    const nome = link.dataset.file.split(/[\\/]/).pop(), riga = +link.dataset.riga;
    if (nome === vFile.nome + "." + vFile.ext) return vaiARiga(riga);
    const cartella = vFile.path.split("/").slice(0, -1).join("/");
    return apriViewer(cartella + "/" + nome, { riga, mantieniOutput: true });  // errore in un altro file del progetto
  }
  const sez = e.target.closest("[data-sez]");
  if (sez) { document.getElementById(sez.dataset.sez)?.scrollIntoView({ block: "start" }); return; }
  const b = e.target.closest("[data-v]");
  if (!b || !vFile) return;
  if (b.dataset.v === "succ") vaiAOccorrenza(dqCur + 1);
  if (b.dataset.v === "prec") vaiAOccorrenza(dqCur - 1);
  if (b.dataset.v === "esegui") esegui();
  if (b.dataset.v === "chiudi-output") { $("#v-out").hidden = true; $("#viewer .riga-sel")?.remove(); }
  if (b.dataset.v === "esegui-altro") apriViewer(b.dataset.path).then(esegui);
  if (b.dataset.v === "chiudi") chiudiViewer();
  if (b.dataset.v === "copia") copia(vTesto);
  if (b.dataset.v === "stampa") window.print();
  if (b.dataset.v === "editor") vFile.remoto ? window.open(vFile.remoto.url, "_blank", "noopener") : apri(vFile.path, prettify(vFile.nome));
  if (b.dataset.v === "mostra") mostra(vFile.path);
  if (b.dataset.v === "md-modo") scriviAppunto($("#v-md").classList.contains("lettura"));
  if (b.dataset.v === "md-ricarica") apriAppunto(vFile);
  if (b.dataset.v === "md-sovrascrivi") salvaAppunto(true);
  if (b.dataset.v === "rinomina") apriRinomina(vFile.path);
  if (b.dataset.v === "converti") convertiInMarkdown(vFile);
  if (b.dataset.v === "elimina") eliminaAppunto();
  if (b.dataset.v === "ripasso") apriRipasso(vFile);
});
$("#viewer [data-v=mostra]").innerHTML = ICON_FOLDER;
$("#viewer [data-v=elimina]").innerHTML = ICON_CESTINO;

// Codice, testo, Word, slide .pptx e PDF nel visualizzatore (dalla ricerca con il termine evidenziato), il resto con l'app predefinita
function apriFile(row, frammento = "", pagina = null) {
  const f = trovaFile(row.dataset.path);
  if (f && (isDocx(f) || isPptx(f))) apriViewer(f.path, { q: $("#q").value.trim(), frammento, pagina });
  else if (f && pagina && f.tipo === "pdf") apriViewer(f.path, { q: $("#q").value.trim(), pagina });
  else if (f && nelPortale(f)) apriViewer(f.path);
  else apri(row.dataset.path, row.dataset.nome);
}
