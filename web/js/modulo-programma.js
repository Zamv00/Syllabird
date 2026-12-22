// Finestra per creare e modificare il programma di una materia: aree, argomenti e parole da cercare.

let modulo = null;  // { materia, firma, iniziale, aree: [{ nome, incolla: elenco incollato o null, argomenti: [{ id, nome, chiavi, codice, parole }] }] }
// parole: le chiavi come testo, separate da virgole; chiavi resta l'elenco originale finché il testo non cambia
const argomentoNuovo = (nome = "") => ({ id: null, nome, chiavi: [], codice: false, parole: "" });
const areaNuova = (nome = "") => ({ nome, incolla: null, argomenti: [] });
const statoModulo = () => JSON.stringify(modulo.aree.map(a => [a.nome, a.incolla || "", a.argomenti.map(x => [x.id, x.nome, x.parole])]));
const programmaDaSalvare = () => !!modulo && statoModulo() !== modulo.iniziale;

async function apriModuloProgramma(materia) {
  const d = await fetch("/api/programma?materia=" + encodeURIComponent(materia)).then(r => r.json()).catch(() => ({ errore: "il portale non risponde" }));
  if (d.errore) return toast(d.errore, true);
  const aree = [];
  d.argomenti.forEach(a => {
    let area = aree.find(x => x.nome === a.area);
    if (!area) aree.push(area = areaNuova(a.area));
    area.argomenti.push({ ...a, parole: a.chiavi.join(", ") });
  });
  if (!aree.length) aree.push({ ...areaNuova(), incolla: "" });
  modulo = { materia, firma: d.firma, aree };
  modulo.iniziale = statoModulo();
  $("#programma-titolo-t").textContent = `Programma di ${trovaMateria(materia).nome}`;
  $("#programma-soglia").textContent = d.soglia === 1 ? "una volta" : d.soglia + " volte";
  erroreProgramma(""); $("#programma-scarta").hidden = true;
  disegnaModulo();
  chiudiMenu(); apriAiuto("programma-sc");
  $("#programma-sc").alChiudere = () => modulo = null;
  $("#programma-sc").trattieni = () => {
    if (!programmaDaSalvare()) return false;
    erroreProgramma("Ci sono modifiche non salvate");
    $("#programma-scarta").hidden = false; $("#programma-scarta").focus();
    return true;
  };
  const primo = $("#programma-corpo textarea, #programma-corpo input");
  if (primo) primo.focus();
}
function erroreProgramma(msg) { $("#programma-errore").textContent = msg; $("#programma-errore").hidden = !msg; }

function disegnaModulo() {
  const b = (azione, testo, titolo, spento = false) => `<button type="button" class="icon-btn" data-prog="${azione}" title="${titolo}" aria-label="${titolo}"${spento ? " disabled" : ""}>${testo}</button>`;
  const ultima = modulo.aree.length - 1;
  $("#programma-corpo").innerHTML = modulo.aree.map((a, i) => `<section class="pr-area" data-i="${i}">
    <div class="pr-testa"><input data-campo="area" maxlength="200" value="${esc(a.nome)}" placeholder="Area, es. Dinamica (facoltativa)" aria-label="Nome dell'area">
      ${b("area-su", "↑", "Sposta su l'area", !i)}${b("area-giu", "↓", "Sposta giù l'area", i === ultima)}${b("area-via", ICON_CESTINO, "Elimina l'area e i suoi argomenti")}</div>
    ${a.argomenti.map((x, j) => `<div class="pr-arg" data-j="${j}">
      <input data-campo="nome" maxlength="200" value="${esc(x.nome)}" placeholder="Argomento" aria-label="Argomento">
      <input data-campo="parole" value="${esc(x.parole)}" placeholder="${x.codice ? "cercato nel codice" : "parole da cercare: di base il nome"}" aria-label="Parole da cercare negli appunti">
      ${b("su", "↑", "Sposta su", !i && !j)}${b("giu", "↓", "Sposta giù", i === ultima && j === a.argomenti.length - 1)}${b("via", "✕", "Elimina l'argomento")}</div>`).join("")}
    ${a.incolla != null ? `<textarea rows="5" data-campo="incolla" aria-label="Elenco di argomenti" placeholder="Incolla o scrivi gli argomenti, uno per riga">${esc(a.incolla)}</textarea>
      <div class="pr-azioni"><button type="button" class="btn primario" data-prog="incolla-ok">Aggiungi all'area</button><button type="button" class="btn" data-prog="incolla-no">Annulla</button></div>`
      : `<div class="pr-azioni"><button type="button" class="btn" data-prog="nuovo">${ICON_PIU} Argomento</button><button type="button" class="btn" data-prog="incolla">📋 Incolla un elenco</button></div>`}
  </section>`).join("");
}
const campoModulo = (i, j, cosa) => $(`#programma-corpo [data-i="${i}"]${j == null ? "" : ` [data-j="${j}"]`} ${cosa}`);

// "1. Vettori", "- Vettori" e "• Vettori" diventano "Vettori"; i doppioni si saltano
function aggiungiElenco(area) {
  const presenti = new Set(modulo.aree.flatMap(a => a.argomenti.map(x => x.nome.trim())));
  const nomi = area.incolla.split("\n").map(r => r.replace(/^\s*(?:[-*•▪]|\d+(?:\.\d+)*[.)])\s+/, "").trim().slice(0, 200)).filter(Boolean);
  const nuovi = nomi.filter(n => !presenti.has(n) && presenti.add(n));
  area.argomenti.push(...nuovi.map(argomentoNuovo));
  if (nuovi.length < nomi.length) toast(`${nomi.length - nuovi.length} già presenti: saltati`);
}
function azioneModulo(azione, i, j) {
  const { aree } = modulo, a = aree[i], arg = a.argomenti;
  let fuoco = null;  // dove torna il cursore dopo il nuovo disegno
  const scambia = (e, x, y) => [e[x], e[y]] = [e[y], e[x]];
  if (azione === "area-su" || azione === "area-giu") {
    const k = i + (azione === "area-su" ? -1 : 1);
    scambia(aree, i, k); fuoco = [k, null, `[data-prog="${azione}"]`];
  } else if (azione === "area-via") { aree.splice(i, 1); if (!aree.length) aree.push(areaNuova()); fuoco = [Math.min(i, aree.length - 1), null, "input"]; }
  else if (azione === "nuovo") { arg.splice(j == null ? arg.length : j + 1, 0, argomentoNuovo()); fuoco = [i, j == null ? arg.length - 1 : j + 1, "input"]; }
  else if (azione === "via") { arg.splice(j, 1); fuoco = arg.length ? [i, Math.min(j, arg.length - 1), "input"] : [i, null, "input"]; }
  else if (azione === "su" || azione === "giu") {  // al bordo di un'area si passa a quella vicina
    const passo = azione === "su" ? -1 : 1, vicino = arg[j + passo];
    let dove = [i, j + passo];
    if (vicino) scambia(arg, j, j + passo);
    else {
      const altra = aree[i + passo].argomenti, [x] = arg.splice(j, 1);
      dove = [i + passo, passo < 0 ? altra.length : 0];
      altra.splice(dove[1], 0, x);
    }
    fuoco = [...dove, `[data-prog="${azione}"]`];
  } else if (azione === "incolla") { a.incolla = ""; fuoco = [i, null, "textarea"]; }
  else {
    if (azione === "incolla-ok") aggiungiElenco(a);
    a.incolla = null; fuoco = [i, null, '[data-prog="incolla"]'];
  }
  disegnaModulo();
  const el = campoModulo(...fuoco);
  if (el) (el.disabled ? campoModulo(fuoco[0], fuoco[1], "input") : el).focus();
}

const postoModulo = el => {
  const riga = el.closest("[data-j]");
  return [+el.closest("[data-i]").dataset.i, riga ? +riga.dataset.j : null];
};
$("#programma-corpo").addEventListener("click", e => {
  const b = e.target.closest("[data-prog]");
  if (b) azioneModulo(b.dataset.prog, ...postoModulo(b));
});
$("#programma-corpo").addEventListener("input", e => {
  const [i, j] = postoModulo(e.target), campo = e.target.dataset.campo;
  if (campo === "area") modulo.aree[i].nome = e.target.value;
  else if (campo === "incolla") modulo.aree[i].incolla = e.target.value;
  else modulo.aree[i].argomenti[j][campo] = e.target.value;
});
$("#programma-corpo").addEventListener("keydown", e => {
  if (e.key !== "Enter" || !e.target.matches("input")) return;
  e.preventDefault();
  azioneModulo("nuovo", ...postoModulo(e.target));  // Invio: argomento successivo
});
$("#programma-area").addEventListener("click", () => {
  modulo.aree.push(areaNuova());
  disegnaModulo(); campoModulo(modulo.aree.length - 1, null, "input").focus();
});
$("#programma-scarta").addEventListener("click", () => chiudiAiuto());

$("#programma-salva").addEventListener("click", async () => {
  // un elenco incollato e non ancora aggiunto non va perso
  modulo.aree.forEach(a => {
    if (a.incolla) aggiungiElenco(a);
    a.incolla = null;
    a.argomenti = a.argomenti.filter(x => x.nome.trim() || x.id != null || x.parole.trim());  // via le righe lasciate vuote
  });
  disegnaModulo();
  if (!programmaDaSalvare()) return chiudiAiuto();
  const argomenti = modulo.aree.flatMap(a => a.argomenti.map(x => ({ id: x.id, area: a.nome, nome: x.nome,
    chiavi: x.parole === x.chiavi.join(", ") ? x.chiavi : x.parole.split(",") })));
  $("#programma-salva").disabled = true;
  const d = await postJSON("/api/programma", { materia: modulo.materia, firma: modulo.firma, argomenti });
  $("#programma-salva").disabled = false;
  if (!d.ok) return erroreProgramma(d.errore);
  chiudiAiuto(false);
  await ricarica();
  toast(argomenti.length ? "Programma salvato" : "Programma eliminato");
});

document.addEventListener("click", e => {
  const b = e.target.closest("[data-modifica-programma]");
  if (b) apriModuloProgramma(b.dataset.modificaProgramma);
});
window.addEventListener("beforeunload", e => { if (programmaDaSalvare()) e.preventDefault(); });
