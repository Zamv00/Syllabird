// Scorciatoie da tastiera. SCORCIATOIE è anche il contenuto della finestra "?": una scorciatoia nuova va aggiunta qui.
const SCORCIATOIE = [
  ["Ovunque", [
    [["?"], "Mostra questo elenco"],
    [["/"], "Cerca file o argomenti"],
    [["g", "h"], "Torna alla home (g, poi h)"],
    [["n"], "Nuova materia"],
    [["Alt", "↑", "↓"], "Sposta la materia selezionata nella barra laterale (oppure trascinala con il mouse)"],
    [["1", "…", "9"], "Apri la materia corrispondente nella barra laterale"],
    [["↑", "↓"], "Scorri file e risultati (dalla ricerca, ↓ va al primo)"],
    [["Invio"], "Apri il file selezionato"],
    [["Esc"], "Chiudi la finestra aperta o svuota la ricerca"],
  ]],
  ["Nel visualizzatore", [
    [["Ctrl", "F"], "Cerca nel file (Invio / Maiusc+Invio: occorrenza successiva / precedente)"],
    [["Ctrl", "G"], "Vai a una riga (codice e testo)"],
    [["Ctrl", "C"], "Senza testo selezionato: copia tutto il file (codice e testo)"],
    [["Ctrl", "Invio"], "Compila ed esegui (file .c)"],
    [["Ctrl", "P"], "Stampa l'appunto o salvalo in PDF (Word e Markdown)"],
    [["Esc"], "Chiudi la ricerca o il visualizzatore"],
  ]],
];
function tasti(ks) { return ks.map(k => k === "…" ? "…" : `<kbd class="k">${esc(k)}</kbd>`).join(ks[0] === "Ctrl" ? " + " : " "); }
$("#aiuto-corpo").innerHTML = SCORCIATOIE.map(([gruppo, righe]) => `<h3>${esc(gruppo)}</h3><table>${
  righe.map(([ks, cosa]) => `<tr><td>${tasti(ks)}</td><td>${esc(cosa)}</td></tr>`).join("")}</table>`).join("") +
  `<p class="nota">Mentre scrivi in un campo di testo le scorciatoie di una sola lettera sono disattivate.</p>`;

const staScrivendo = () => { const a = document.activeElement; return !!a && (a.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)); };
const righeVisibili = () => [...$("#main").querySelectorAll(".row")].filter(r => r.offsetParent !== null);
function spostaRiga(passo) {
  const righe = righeVisibili(), att = document.activeElement, i = righe.indexOf(att);
  if (att === $("#q")) { if (passo > 0 && righe.length) righe[0].focus(); return; }
  if (i < 0) { if (righe.length) righe[passo > 0 ? 0 : righe.length - 1].focus(); return; }
  if (i + passo < 0) { if ($("#q").value) $("#q").focus(); return; }  // dal primo risultato si torna alla ricerca
  righe[Math.min(i + passo, righe.length - 1)].focus();
}
let attesaG = 0;
document.addEventListener("keydown", e => {
  if (trascina && trascina.attivo) {  // durante il trascinamento solo Esc, che lo annulla
    e.preventDefault();
    if (e.key === "Escape") fineTrascina(false);
    return;
  }
  const viewerAperto = $("#viewer").classList.contains("open"), ctrl = e.ctrlKey || e.metaKey, k = e.key.toLowerCase();
  const finestra = document.querySelector(".aiuto-sc.open");
  if (e.key === "Tab" && (finestra || (viewerAperto && !pannelloAperto()))) return tieniFuoco(e, finestra || $("#viewer .sheet"));
  if (finestra) {
    if (e.key === "Escape" || (e.key === "?" && $("#aiuto-sc").classList.contains("open"))) { e.preventDefault(); lasciaFinestra(); }
    return;
  }
  if (e.key === "Escape") { if (chiudiNote() || chiudiViewer() || chiudiMenu()) return; $("#q").value = ""; $("#q").blur(); render(); return; }
  if (viewerAperto) {
    if (ctrl && e.key === "Enter") { e.preventDefault(); return esegui(); }
    if (ctrl && !e.altKey && k === "f" && !($("#v-code").hidden && $("#v-doc").hidden)) {
      e.preventDefault(); $("#v-riga").hidden = true; $("#v-cerca").hidden = false; $("#v-q").focus(); $("#v-q").select(); return;
    }
    if (ctrl && !e.altKey && k === "g" && !$("#v-code").hidden) { e.preventDefault(); return chiediRiga(); }
    if (ctrl && !e.altKey && k === "c" && !$("#v-code").hidden && vTesto && !staScrivendo() && !String(getSelection())) {
      e.preventDefault(); return copia(vTesto);
    }
    return;  // con il visualizzatore aperto valgono solo le sue scorciatoie
  }
  if (e.altKey && (e.key === "ArrowDown" || e.key === "ArrowUp") && document.activeElement.matches("#nav [data-materia]")) {
    e.preventDefault(); return spostaConTastiera(document.activeElement.dataset.materia, e.key === "ArrowDown" ? 1 : -1);
  }
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    if (staScrivendo() && document.activeElement !== $("#q")) return;
    e.preventDefault(); return spostaRiga(e.key === "ArrowDown" ? 1 : -1);
  }
  if (e.key === "Enter" && document.activeElement.classList.contains("row")) return apriFile(document.activeElement);
  if ((e.key === "Enter" || e.key === " ") && document.activeElement.matches("div[data-go], div[data-riprendi]")) { e.preventDefault(); return document.activeElement.click(); }
  if (staScrivendo() || ctrl || e.altKey) return;  // niente scorciatoie di una lettera mentre si scrive
  if (e.key === "?") { e.preventDefault(); return apriAiuto(); }
  if (e.key === "/") { e.preventDefault(); $("#q").focus(); return; }
  if (k === "n" && !e.shiftKey) { e.preventDefault(); return apriModuloMateria(); }
  if (attesaG && Date.now() - attesaG < 1500 && k === "h") { attesaG = 0; e.preventDefault(); return go("home"); }
  attesaG = k === "g" ? Date.now() : 0;
  if (/^[1-9]$/.test(e.key)) {
    const m = ordineNav()[+e.key - 1];
    if (m) { e.preventDefault(); go(m.path); }
  }
});
$("#q").addEventListener("input", render);
$("#q").addEventListener("keydown", e => { if (e.key === "Enter" || e.key === "ArrowDown") chiudiMenu(); });  // finestra stretta: mostra i risultati
