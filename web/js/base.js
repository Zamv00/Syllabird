// Costanti e funzioni comuni a tutta la pagina.

const TIPI = {
  word: { label: "DOC", color: "var(--word)" },   pdf: { label: "PDF", color: "var(--pdf)" },
  slide: { label: "PPT", color: "var(--slide)" }, codice: { label: "C", color: "var(--codice)" },
  excel: { label: "XLS", color: "var(--excel)" }, testo: { label: "TXT", color: "var(--testo)" },
  immagine: { label: "IMG", color: "var(--immagine)" },
};
const LEGGIBILI = ["codice", "testo"];
const isDocx = f => f.ext.toLowerCase() === "docx";
const isPptx = f => f.ext.toLowerCase() === "pptx";
const nelPortale = f => isDocx(f) || isPptx(f) || f.tipo === "pdf" || LEGGIBILI.includes(f.tipo);  // si aprono nel visualizzatore
const PALETTE = ["#2f5bd3", "#c4302b", "#2e7d4f", "#c55a11", "#8a4baf", "#0f8a8a", "#b0306e", "#6b7f1f"];
const SECTION_ICONS = { appunti: "📝", esercizi: "💻", slides: "📽️", slide: "📽️", esami: "🎯", lezioni: "🎓" };

let albero = null, materie = [], current = "home";
let avvisi = [];  // errori nei file di configurazione, mostrati in cima alla pagina
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

function allFiles(node) {
  return [...node.files, ...node.cartelle.flatMap(allFiles)];
}
// Anche nelle materie nascoste: la loro pagina funziona come le altre
const trovaMateria = path => tutteMaterie.find(m => m.path === path);
const trovaFile = path => tutteMaterie.flatMap(allFiles).find(f => f.path === path);

const infoMateria = m => [m.cfu != null && m.cfu + " CFU", m.docente && "prof. " + m.docente].filter(Boolean);
const prettify = n => n.replace(/_/g, " ").replace(/\s+/g, " ").trim();
const fmtDate = t => new Date(t * 1000).toLocaleDateString("it-IT", { day: "numeric", month: "short", year: "numeric" });
const fmtSize = b => b > 1048576 ? (b / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(b / 1024)) + " KB";
const materiaOf = path => tutteMaterie.find(m => path.startsWith(m.path + "/"));

const getRecenti = () => JSON.parse(localStorage.getItem("recenti") || "[]");
function addRecente(path) {
  const r = [path, ...getRecenti().filter(p => p !== path)].slice(0, 8);
  localStorage.setItem("recenti", JSON.stringify(r));
}

async function postJSON(url, dati) {
  let d;
  try {
    const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(dati) });
    d = await r.json();
  } catch (e) { d = { ok: false, errore: "il portale non risponde" }; }
  if (!d.ok) toast(d.errore || "Operazione non riuscita", true);
  return d;
}
async function apri(path, nome) {
  const r = await postJSON("/api/apri", { path });
  if (!r.ok) return;
  if (nome) addRecente(path);
  toast(nome ? `Apertura di “${nome}”…` : "Cartella aperta");
}
const mostra = path => postJSON("/api/mostra", { path });
let tt;
// azione: { testo, fai } aggiunge un pulsante, e il messaggio resta più a lungo
function toast(msg, err, azione) {
  const t = $("#toast"); t.textContent = msg; t.className = "toast show" + (err ? " err" : "") + (azione ? " con-azione" : "");
  if (azione) {
    const b = t.appendChild(Object.assign(document.createElement("button"), { textContent: azione.testo }));
    b.addEventListener("click", () => { t.className = "toast"; azione.fai(); });
  }
  clearTimeout(tt); tt = setTimeout(() => t.className = "toast", azione ? 8000 : 2200);
}

const ICON_FOLDER = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>`;
const ICON_PIU = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>`;
const ICON_IMPORTA = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M17 8l-5-5-5 5"/><path d="M12 3v12"/></svg>`;
const ICON_BACKUP = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5"/><path d="M12 15V3"/></svg>`;
const ICON_EYE = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>`;
const ICON_PLAY = `<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M7 4.5v15a1 1 0 0 0 1.5.86l12.5-7.5a1 1 0 0 0 0-1.72L8.5 3.64A1 1 0 0 0 7 4.5z"/></svg>`;
const ICON_EDIT = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/></svg>`;
const ICON_RINOMINA = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 7H4a1 1 0 0 0-1 1v8a1 1 0 0 0 1 1h6M18 7h2a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1h-2M14 4v16M12 4h4M12 20h4"/></svg>`;
const ICON_CALENDARIO = `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4M12 13v5M9.5 15.5h5"/></svg>`;
const ICON_CESTINO = `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4h6v3"/></svg>`;
const CHEV = `<svg class="chev" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="m6 9 6 6 6-6"/></svg>`;

// Minuscolo e senza accenti, senza cambiare la lunghezza: come normalizza() in backend/word.py
const norm = s => s.split("").map(c => { const b = c.normalize("NFD")[0].toLowerCase(); return b.length === 1 ? b : c; }).join("");
const termini = q => [...new Set(norm(q).split(/\s+/).filter(Boolean))];

function highlight(text, q) {
  const ts = q ? termini(q) : [];
  if (!ts.length) return esc(text);
  const t = norm(text), range = [];
  ts.forEach(x => { for (let i = t.indexOf(x); i >= 0; i = t.indexOf(x, i + x.length)) range.push([i, i + x.length]); });
  if (!range.length) return esc(text);
  range.sort((a, b) => a[0] - b[0]);
  let out = "", pos = 0;
  for (const [a, b] of range) {
    if (b <= pos) continue;
    const da = Math.max(a, pos);
    out += esc(text.slice(pos, da)) + "<mark>" + esc(text.slice(da, b)) + "</mark>";
    pos = b;
  }
  return out + esc(text.slice(pos));
}

// Riquadro richiudibile: lo stato aperto o chiuso resta salvato nel browser
function blocco({ chiave, icona, titolo, conta = "", extra = "", corpo, classe = "", attr = "" }) {
  const chiuso = localStorage.getItem(chiave) === "1";
  return `<section class="block${chiuso ? " closed" : ""}" data-key="${esc(chiave)}"${attr}>
    <header>${CHEV}<span>${icona}</span><h2>${esc(titolo)}</h2>${conta === "" ? "" : `<span class="count">${conta}</span>`}${extra}</header>
    <div class="body${classe ? " " + classe : ""}">${corpo}</div></section>`;
}
