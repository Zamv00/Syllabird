// Barra laterale: elenco delle materie e riordino.

// Materie nell'ordine della barra laterale: i tasti 1-9 le aprono
function ordineNav() {
  const groups = {};
  materie.forEach(m => (groups[m.anno + "/" + m.semestre] ||= []).push(m));
  return Object.values(groups).flat();
}
function renderNav() {
  // durante il trascinamento compaiono anche gli anni e semestri vuoti, come punti di arrivo
  const gruppi = [], tutti = trascina && trascina.attivo;
  const gruppo = (anno, sem) => gruppi.find(g => g.anno === anno && g.sem === sem) || (gruppi.push({ anno, sem, lista: [] }), gruppi[gruppi.length - 1]);
  if (tutti) ANNI.forEach(a => SEMESTRI.forEach(s => gruppo(a, s)));
  materie.forEach(m => gruppo(m.anno, m.semestre).lista.push(m));
  if (tutti) gruppi.sort((a, b) => posto(a.anno, ANNI) - posto(b.anno, ANNI) || a.anno.localeCompare(b.anno) || posto(a.sem, SEMESTRI) - posto(b.sem, SEMESTRI) || a.sem.localeCompare(b.sem));
  const ordine = ordineNav();
  const voce = m => `<button class="nav-item${current === m.path ? " active" : ""}${tutti && trascina.path === m.path ? " sollevata" : ""}" data-go="${esc(m.path)}" data-materia="${esc(m.path)}"
      title="${ordine.indexOf(m) >= 0 && ordine.indexOf(m) < 9 ? `Scorciatoia: ${ordine.indexOf(m) + 1} · ` : ""}Trascinala per spostarla">
      <span class="dot" style="background:${m.color}"></span>${esc(m.nome)}<span class="count">${allFiles(m).length}</span></button>`;
  let html = `<button class="nav-item${current === "home" ? " active" : ""}" data-go="home">🏠 Home</button>
    <button class="nav-item${current === "libretto" ? " active" : ""}" data-go="libretto">🎓 Libretto</button>`;
  for (const g of gruppi)
    html += `<div class="nav-group" data-anno="${esc(g.anno)}" data-sem="${esc(g.sem)}"><div class="nav-label">${esc(etichettaAnno(g.anno) + " - " + etichettaSemestre(g.sem))}</div>` +
      (g.lista.map(voce).join("") || `<div class="nav-vuoto"></div>`) + `</div>`;
  const nascoste = tutteMaterie.filter(m => m.nascosta);
  if (nascoste.length) html += `<details class="nav-nascoste"${nascoste.some(m => m.path === current) ? " open" : ""}><summary>Nascoste (${nascoste.length})</summary>${nascoste.map(voce).join("")}</details>`;
  html += `<div class="nav-azioni"><button class="nav-item" data-nuova-materia title="Crea una materia (n)">＋ Nuova materia</button>${albero && albero.cestino ? `<button class="nav-item" data-cestino title="Appunti eliminati, da recuperare o cancellare">${ICON_CESTINO} Cestino<span class="count">${albero.cestino}</span></button>` : ""}</div>`;
  $("#nav").innerHTML = html;
}

// Riordino: con il mouse si trascina subito; su touch dopo una breve pressione, per non confonderlo con lo scorrimento.
let trascina = null, ignoraClic = false;
const PRESSIONE = 300;  // ms da tenere premuto su touch prima di poter trascinare
const SOGLIA = 5;      // px di movimento con il mouse che fanno partire il trascinamento
const vociNav = () => materie.map(m => ({ materia: m.path, anno: m.anno, semestre: m.semestre }));
// Il nuovo ordine si vede subito e si salva in background; se il server rifiuta, si ricaricano i dati salvati.
async function salvaOrdine(voci, messaggio) {
  if (JSON.stringify(voci) === JSON.stringify(vociNav())) return renderNav();
  const config = albero.config_materie = albero.config_materie || {}, contatori = {};
  const aperta = tutteMaterie.find(m => m.path === current), primaAperta = aperta && aperta.anno + "/" + aperta.semestre;
  voci.forEach(v => {
    const g = v.anno + "/" + v.semestre;
    contatori[g] = (contatori[g] || 0) + 1;
    config[v.materia] = { ...config[v.materia], anno: v.anno, semestre: v.semestre, ordine: contatori[g] };
  });
  materie = buildMaterie(albero);
  const ora = tutteMaterie.find(m => m.path === current);
  if (ora && ora.anno + "/" + ora.semestre !== primaAperta) render(); else renderNav();
  if (messaggio) toast(messaggio);
  const d = await postJSON("/api/materie", { azione: "organizza", materie: voci });
  if (!d.ok) await ricarica();
}
$("#nav").addEventListener("pointerdown", e => {
  const it = e.target.closest(".nav-item[data-materia]");
  if (!it || e.button !== 0 || trascina || it.closest(".nav-nascoste")) return;
  const mouse = e.pointerType === "mouse";
  trascina = { path: it.dataset.materia, x: e.clientX, y: e.clientY, attivo: false, mouse,
    timer: mouse ? null : setTimeout(() => iniziaTrascina(), PRESSIONE) };
});
function iniziaTrascina() {
  const m = materie.find(x => x.path === trascina.path);
  if (!m) { trascina = null; return; }
  trascina.attivo = true;
  document.body.classList.add("trascinando");
  if (navigator.vibrate) navigator.vibrate(15);
  renderNav();
  const f = document.createElement("div");
  f.className = "nav-fantasma";
  f.innerHTML = `<span class="dot" style="background:${m.color}"></span>${esc(m.nome)}`;
  document.body.appendChild(f);
  trascina.fantasma = f;
  muoviTrascina(trascina.x, trascina.y);
}
function puntoDiArrivo(x, y) {
  const el = document.elementFromPoint(x, y), g = el && el.closest(".nav-group[data-anno]");
  if (!g) return null;
  const righe = [...g.querySelectorAll(".nav-item[data-materia]:not(.sollevata)")];
  const i = righe.findIndex(r => { const b = r.getBoundingClientRect(); return y < b.top + b.height / 2; });
  return { g, righe, prima: i >= 0 ? righe[i] : null };
}
function muoviTrascina(x, y) {
  trascina.x = x; trascina.y = y;
  trascina.fantasma.style.transform = `translate(${x + 12}px, ${y - 14}px)`;
  $("#nav").querySelectorAll(".prima,.dopo,.linea").forEach(el => el.classList.remove("prima", "dopo", "linea"));
  const a = puntoDiArrivo(x, y);
  trascina.arrivo = a;
  if (a) {  // linea di inserimento: sopra una materia, sotto l'ultima o sotto il titolo di un semestre vuoto
    if (a.prima) a.prima.classList.add("prima");
    else if (a.righe.length) a.righe[a.righe.length - 1].classList.add("dopo");
    else { const v = a.g.querySelector(".nav-vuoto"); if (v) v.classList.add("linea"); }
  }
  const nav = $("#nav"), b = nav.getBoundingClientRect();
  if (y < b.top + 36) nav.scrollTop -= 10; else if (y > b.bottom - 36) nav.scrollTop += 10;
}
function fineTrascina(conferma) {
  const t = trascina;
  trascina = null;
  clearTimeout(t.timer);
  if (!t.attivo) return;
  ignoraClic = true; setTimeout(() => { ignoraClic = false; }, 400);  // il rilascio non apre la materia
  document.body.classList.remove("trascinando");
  t.fantasma.remove();
  if (!conferma || !t.arrivo) return renderNav();
  const anno = t.arrivo.g.dataset.anno, semestre = t.arrivo.g.dataset.sem, prima = t.arrivo.prima && t.arrivo.prima.dataset.materia;
  const voci = vociNav(), i = voci.findIndex(v => v.materia === t.path), m = materie.find(x => x.path === t.path);
  const [voce] = voci.splice(i, 1);
  let k = prima ? voci.findIndex(v => v.materia === prima) : -1;
  if (k < 0) k = voci.reduce((u, v, j) => v.anno === anno && v.semestre === semestre ? j + 1 : u, voci.length);
  voci.splice(k, 0, { ...voce, anno, semestre });
  const altrove = voce.anno !== anno || voce.semestre !== semestre;
  salvaOrdine(voci, altrove ? `"${m.nome}" spostata in ${etichettaAnno(anno)}, ${etichettaSemestre(semestre)}` : "");
}
document.addEventListener("pointermove", e => {
  if (!trascina) return;
  if (!trascina.attivo) {
    const mosso = Math.hypot(e.clientX - trascina.x, e.clientY - trascina.y) > SOGLIA;
    if (mosso && trascina.mouse) { e.preventDefault(); iniziaTrascina(); muoviTrascina(e.clientX, e.clientY); }
    else if (mosso) { clearTimeout(trascina.timer); trascina = null; }  // touch mosso subito: è uno scorrimento
    return;
  }
  e.preventDefault();
  muoviTrascina(e.clientX, e.clientY);
});
document.addEventListener("pointerup", () => { if (trascina) fineTrascina(true); });
document.addEventListener("pointercancel", () => { if (trascina) fineTrascina(false); });
document.addEventListener("touchmove", e => { if (trascina && trascina.attivo) e.preventDefault(); }, { passive: false });
document.addEventListener("contextmenu", e => { if (trascina) e.preventDefault(); });  // pressione lunga su touch
document.addEventListener("click", e => { if (ignoraClic) { e.preventDefault(); e.stopPropagation(); ignoraClic = false; } }, true);
// Alt+↑/↓: sposta la materia selezionata dentro il suo anno e semestre
function spostaConTastiera(path, passo) {
  const voci = vociNav(), i = voci.findIndex(v => v.materia === path);
  const j = i + passo, v = voci[i];
  if (!voci[j] || voci[j].anno !== v.anno || voci[j].semestre !== v.semestre) return;
  [voci[i], voci[j]] = [voci[j], voci[i]];
  salvaOrdine(voci).then(() => { const b = $(`#nav [data-materia="${CSS.escape(path)}"]`); b && b.focus(); });
}
