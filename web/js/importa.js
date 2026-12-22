// Importa file in una materia: pulsante "Importa" o trascinamento sulla pagina della materia.
const MAX_IMPORTA = 200 * 1024 * 1024;  // come MAX_FILE in backend/importa.py
const NUOVA_CARTELLA = "\n";  // valore dell'opzione "Nuova cartella", impossibile come nome
let daImportare = null;  // { materia, files }

// Unico punto che sa dove finiscono i file: la cartella dei dati
async function salvaFile(materia, cartella, file, seEsiste) {
  const q = new URLSearchParams({ materia, cartella, nome: file.name, se_esiste: seEsiste });
  try {
    const r = await fetch("/api/importa?" + q, { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file });
    return await r.json();
  } catch {
    return { ok: false, errore: "server non raggiungibile" };
  }
}

const estensione = nome => (nome.match(/\.[^.]+$/) || [""])[0].toLowerCase();
const nomeCartella = c => c ? c.split("/").join(" › ") : "Cartella della materia";
const sottocartelle = (nodo, base) => nodo.cartelle.flatMap(c => [c.path.slice(base.length + 1), ...sottocartelle(c, base)]);

function problema(file) {
  if (file.name.startsWith(".")) return "file nascosto";
  if (!albero.estensioni.includes(estensione(file.name))) return "tipo non ammesso";
  if (file.size > MAX_IMPORTA) return "troppo grande (massimo 200 MB)";
  return "";
}

// Menu delle cartelle di una materia, con "Nuova cartella" che mostra il campo .nuova-cartella del modulo
function riempiCartelle(form, m, scelta) {
  form.cartella.innerHTML = ["", ...sottocartelle(m, m.path)].map(c => `<option value="${esc(c)}"${c === scelta ? " selected" : ""}>${esc(nomeCartella(c))}</option>`).join("") +
    `<option value="${NUOVA_CARTELLA}">+ Nuova cartella…</option>`;
  form.nuova.value = "";
  form.querySelector(".nuova-cartella").hidden = true;
}
// Cartella scelta nel modulo, relativa alla materia; null se è "Nuova cartella" senza nome
function cartellaScelta(form) {
  const nuova = form.cartella.value === NUOVA_CARTELLA;
  const c = (nuova ? form.nuova.value : form.cartella.value).trim().replace(/^[\\/]+|[\\/]+$/g, "");
  return nuova && !c ? null : c;
}
document.addEventListener("change", e => {
  const s = e.target.closest("select[name=cartella]");
  if (!s || !s.form) return;
  const campo = s.form.querySelector(".nuova-cartella");
  campo.hidden = s.value !== NUOVA_CARTELLA;
  if (!campo.hidden) s.form.nuova.focus();
});

function apriImporta(materia, files, cartella = null) {
  const m = tutteMaterie.find(x => x.path === materia);
  if (!m || !files.length) return;
  daImportare = { materia, files: [...files] };
  const cartelle = sottocartelle(m, m.path);
  if (cartella === null) {  // slide e PDF vanno in Slides, se c'è
    const slide = daImportare.files.every(f => [".pdf", ".ppt", ".pptx"].includes(estensione(f.name)));
    cartella = (slide && cartelle.find(c => /^slides?$/i.test(c))) || "";
  }
  riempiCartelle($("#importa-form"), m, cartella); erroreImporta("");
  $("#importa-titolo-t").textContent = "Importa in " + m.nome;
  $("#importa-file").innerHTML = daImportare.files.map(x => {
    const p = problema(x);
    return `<li${p ? ' class="no"' : ""}><span>${esc(x.name)}</span><span>${p ? "✕ " + esc(p) : fmtSize(x.size)}</span></li>`;
  }).join("");
  chiudiMenu(); apriAiuto("importa-sc");
  $("#importa-invia").focus();
}
function erroreImporta(msg) { $("#importa-errore").textContent = msg; $("#importa-errore").hidden = !msg; }

$("#importa-form").addEventListener("submit", e => {
  e.preventDefault();
  const cartella = cartellaScelta(e.target);
  if (cartella === null) return erroreImporta("Scrivi il nome della nuova cartella");
  const validi = daImportare.files.filter(x => !problema(x));
  if (!validi.length) return erroreImporta("Nessuno di questi file si può importare");
  chiudiAiuto(false);
  importa(daImportare.materia, cartella, validi, daImportare.files.length - validi.length);
});

async function importa(materia, cartella, files, scartati) {
  const m = tutteMaterie.find(x => x.path === materia);
  const presenti = new Set(allFiles(m).map(f => f.path.toLowerCase()));
  const errori = [];
  let fatti = 0;
  for (const [i, file] of files.entries()) {
    toast(files.length > 1 ? `Importazione ${i + 1} di ${files.length}: ${file.name}` : `Importazione di ${file.name}…`);
    const path = [materia, cartella, file.name].filter(Boolean).join("/").toLowerCase();
    let modo = presenti.has(path) ? await chiediSeEsiste(file.name) : "chiedi";
    if (modo === "salta") continue;
    let d = await salvaFile(materia, cartella, file, modo);
    if (d.esiste) {  // comparso nel frattempo
      modo = await chiediSeEsiste(file.name);
      if (modo === "salta") continue;
      d = await salvaFile(materia, cartella, file, modo);
    }
    if (d.ok) fatti++; else errori.push(`${file.name}: ${d.errore}`);
  }
  if (fatti) await ricarica();
  if (errori.length) return toast(errori[0] + (errori.length > 1 ? ` (e altri ${errori.length - 1} errori)` : ""), true);
  const saltati = scartati ? ` · ${scartati} non ${scartati === 1 ? "ammesso" : "ammessi"}` : "";
  if (fatti) toast(`${fatti === 1 ? "1 file importato" : fatti + " file importati"} in ${nomeCartella(cartella)}${saltati}`);
}

// File con lo stesso nome: "sostituisci", "tieni" (entrambi) o "salta"
async function chiediSeEsiste(nome) {
  return await chiedi({
    titolo: "File già presente", annulla: "Salta",
    testo: `Nella cartella c'è già <b>${esc(nome)}</b>. Vuoi sostituirlo o tenere entrambi i file?`,
    pulsanti: [{ valore: "tieni", testo: "Tieni entrambi" }, { valore: "sostituisci", testo: "Sostituisci", classe: "btn primario" }],
  }) || "salta";
}

let importaIn = null;
document.addEventListener("click", e => {
  const b = e.target.closest("[data-importa]");
  if (!b) return;
  importaIn = b.dataset.importa;
  $("#importa-input").value = "";
  $("#importa-input").click();
});
$("#importa-input").addEventListener("change", e => apriImporta(importaIn, e.target.files));

// Trascinamento: la pagina della materia accetta i file; rilasciati su una sezione vanno nella sua cartella
const conFile = e => [...e.dataTransfer.types].includes("Files");
const materiaAperta = () => tutteMaterie.find(m => m.path === current);
let rilascioTimer = null;
$("#pagina").addEventListener("dragover", e => {
  if (!conFile(e)) return;
  const m = materiaAperta();
  e.dataTransfer.dropEffect = m ? "copy" : "none";
  if (!m) return;
  $("#pagina").dataset.rilascia = "Rilascia per importare in " + m.nome;
  $("#pagina").classList.add("rilascia");
  clearTimeout(rilascioTimer);
  rilascioTimer = setTimeout(() => $("#pagina").classList.remove("rilascia"), 150);
});
$("#pagina").addEventListener("drop", e => {
  const m = materiaAperta();
  if (!conFile(e) || !m) return;
  $("#pagina").classList.remove("rilascia");
  const chiave = e.target.closest("section.block")?.dataset.key || "", p = chiave.slice("closed:".length);
  const cartella = p === m.path ? "" : sottocartelle(m, m.path).find(c => m.path + "/" + c === p);
  apriImporta(m.path, e.dataTransfer.files, cartella === undefined ? null : cartella);
});
// Un file rilasciato fuori dalla materia non deve aprirsi al posto del portale
window.addEventListener("dragover", e => conFile(e) && e.preventDefault());
window.addEventListener("drop", e => conFile(e) && e.preventDefault());
