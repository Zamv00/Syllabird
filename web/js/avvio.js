// Clic, menu, tema e primo caricamento.

document.addEventListener("click", e => {
  if (e.target.closest("#viewer")) return;
  const link = e.target.closest("a[data-file]");
  if (link) {  // file in cui è stato trovato un argomento
    const f = trovaFile(link.dataset.file);
    if (f && nelPortale(f)) apriViewer(f.path); else if (f) apri(f.path, prettify(f.nome));
    return;
  }
  const mat = e.target.closest("[data-nuova-materia],[data-modifica-materia],[data-elimina-materia]");
  if (mat) {
    if (mat.dataset.eliminaMateria !== undefined) return apriElimina(mat.dataset.eliminaMateria);
    return apriModuloMateria(mat.dataset.modificaMateria || null);
  }
  const rip = e.target.closest("[data-riprendi]");
  if (rip) return apriFile({ dataset: { path: rip.dataset.riprendi, nome: rip.dataset.nome } });
  const an = e.target.closest("[data-avanz]");
  if (an) {  // cerchio o «Cosa manca» in home: pagina della materia, sul dettaglio dell'avanzamento
    filtroProgramma[an.dataset.avanz] = an.classList.contains("cosa-manca") ? "mancanti" : "tutti";
    go(an.dataset.avanz);
    const b = document.getElementById("avanzamento");
    if (b) { b.classList.remove("closed"); b.scrollIntoView({ block: "start" }); }
    return;
  }
  const el = e.target.closest("[data-go],[data-apri-dir],[data-mostra],[data-rinomina],[data-editor],[data-esegui],[data-stop],.row,.block > header");
  if (!el) return;
  if (el.hasAttribute("data-stop")) return;
  if (el.dataset.go !== undefined) return go(el.dataset.go);
  if (el.dataset.apriDir !== undefined) { e.stopPropagation(); return apri(el.dataset.apriDir); }
  if (el.dataset.mostra !== undefined) { e.stopPropagation(); return mostra(el.dataset.mostra); }
  if (el.dataset.rinomina !== undefined) return apriRinomina(el.dataset.rinomina);
  if (el.dataset.esegui !== undefined) return apriViewer(el.dataset.esegui).then(esegui);
  if (el.dataset.editor !== undefined) { const r = el.closest(".row"); return apri(el.dataset.editor, r && r.dataset.nome); }
  if (el.classList.contains("row")) {
    const snip = e.target.closest(".snip");
    return apriFile(el, snip ? snip.textContent : "", snip ? +snip.dataset.pagina || null : null);
  }
  if (el.matches(".block > header")) {
    const b = el.parentElement; b.classList.toggle("closed");
    localStorage.setItem(b.dataset.key, b.classList.contains("closed") ? "1" : "0");
  }
});

// Menu a scomparsa delle finestre strette
function chiudiMenu() {
  if (!document.body.classList.contains("menu-aperto")) return false;
  document.body.classList.remove("menu-aperto"); $("#menu-btn").setAttribute("aria-label", "Apri il menu");
  return true;
}
$("#menu-btn").addEventListener("click", () => {
  const aperto = document.body.classList.toggle("menu-aperto");
  $("#menu-btn").setAttribute("aria-label", aperto ? "Chiudi il menu" : "Apri il menu");
});
$("#velo").addEventListener("click", chiudiMenu);

// Tema: senza una scelta salvata segue il sistema; il pulsante passa all'altro tema
const ICON_SOLE = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>`;
const ICON_LUNA = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>`;
const sistemaScuro = matchMedia("(prefers-color-scheme: dark)");
function applicaTema() {
  let scelta = null; try { scelta = localStorage.getItem("tema"); } catch {}
  const scuro = scelta === "scuro" || (scelta !== "chiaro" && sistemaScuro.matches);
  document.documentElement.dataset.tema = scuro ? "scuro" : "chiaro";
  $("#tema").innerHTML = scuro ? ICON_SOLE : ICON_LUNA;
  $("#tema").title = scuro ? "Passa al tema chiaro" : "Passa al tema scuro";
  $("#tema").setAttribute("aria-label", $("#tema").title);
}
$("#tema").addEventListener("click", () => {
  try { localStorage.setItem("tema", document.documentElement.dataset.tema === "scuro" ? "chiaro" : "scuro"); } catch {}
  applicaTema();
});
sistemaScuro.addEventListener("change", applicaTema);
window.addEventListener("storage", e => { if (e.key === "tema") applicaTema(); });  // altre schede del portale
applicaTema();
window.addEventListener("focus", carica);  // i file nuovi compaiono tornando sulla pagina

const paginaIndirizzo = () => { try { return decodeURIComponent(location.hash.slice(1)) || "home"; } catch { return "home"; } };
window.addEventListener("hashchange", () => {  // Indietro e Avanti del browser
  if (paginaIndirizzo() === current) return;
  if (finestraTrattenuta()) return history.replaceState(null, "", current === "home" ? "#" : "#" + encodeURIComponent(current));
  chiudiAiuto(false); chiudiNote(); chiudiViewer();
  go(paginaIndirizzo());
});

current = paginaIndirizzo();
carica();
