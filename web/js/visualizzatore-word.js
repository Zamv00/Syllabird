// Visualizzatore Word e slide .pptx: HTML generato dal server o testo delle slide, indice e ricerca nel testo.
let dqMarks = [], dqCur = -1;
async function apriDocx(f, q, frammento) {
  const body = $("#v-docbody");
  body.innerHTML = `<div class="vmsg">Caricamento…</div>`; $("#v-indice").innerHTML = "";
  $("#v-q").value = q || ""; $("#v-qn").textContent = ""; dqMarks = []; dqCur = -1;
  try {
    const r = await fetch("/api/docx?p=" + encodeURIComponent(f.path));
    const d = await r.json();
    if (!r.ok) throw new Error(d.errore || "errore");
    if (vFile !== f) return;  // nel frattempo è stato aperto un altro file
    // il server ha già escapato tutto il testo del documento
    body.innerHTML = d.html.trim() ? d.html : `<div class="vmsg">Il documento è vuoto</div>`;
    body.scrollTop = 0;
    const sez = d.titoli.filter(t => t.livello > 1).length;
    $("#v-meta").textContent = [sez ? `${sez} sezioni` : null, f.size != null ? fmtSize(f.size) : null, f.mtime ? "modificato " + fmtDate(f.mtime) : null].filter(Boolean).join(" · ");
    $("#v-indice").innerHTML = d.titoli.length
      ? `<div class="nav-label">Indice</div>` + d.titoli.map(t => `<a class="l${t.livello}" data-sez="${esc(t.id)}">${esc(t.testo)}</a>`).join("")
      : `<div class="nav-label">Nessuna sezione</div>`;
    if (q) cercaNelDoc(q, frammento); else aggiornaIndice();
  } catch (e) {
    body.innerHTML = `<div class="vmsg">Impossibile mostrare il documento: ${esc(e.message)}</div>`;
    $("#v-meta").textContent = "";
  }
}
// Slide .pptx: solo il testo, slide per slide, con le note del relatore
async function apriPptx(f, q, frammento, pagina) {
  const body = $("#v-docbody");
  body.innerHTML = `<div class="vmsg">Caricamento…</div>`; $("#v-indice").innerHTML = "";
  $("#v-q").value = q || ""; $("#v-qn").textContent = ""; dqMarks = []; dqCur = -1;
  try {
    const r = await fetch("/api/pptx?p=" + encodeURIComponent(f.path));
    const d = await r.json();
    if (!r.ok) throw new Error(d.errore || "errore");
    if (vFile !== f) return;  // nel frattempo è stato aperto un altro file
    const paragrafi = testi => testi.map(t => `<p>${esc(t)}</p>`).join("");
    body.innerHTML = d.slide.some(s => s.titolo || s.testo.length || s.note.length)
      ? d.slide.map((s, i) => `<section><h2 id="slide-${i + 1}"><span class="num">Slide ${i + 1}</span>${s.titolo ? " · " + esc(s.titolo) : ""}</h2>` +
          (s.testo.length ? paragrafi(s.testo) : `<p class="vuota">Nessun testo in questa slide</p>`) +
          (s.note.length ? `<div class="note-relatore"><b>Note del relatore</b>${paragrafi(s.note)}</div>` : "") + "</section>").join("")
      : `<div class="vmsg">Nelle slide non c'è testo da mostrare: aprile con l'app</div>`;
    body.scrollTop = 0;
    $("#v-meta").textContent = [`${d.slide.length} slide`, f.size != null ? fmtSize(f.size) : null, f.mtime ? "modificato " + fmtDate(f.mtime) : null].filter(Boolean).join(" · ");
    $("#v-indice").innerHTML = `<div class="nav-label">Slide</div>` + d.slide.map((s, i) =>
      `<a class="l2" data-sez="slide-${i + 1}">${i + 1}. ${esc(s.titolo || s.testo[0] || "")}</a>`).join("");
    const slide = pagina && document.getElementById("slide-" + pagina)?.parentElement;
    if (q) {
      cercaNelDoc(q, frammento);
      // dalla ricerca: l'occorrenza nella slide indicata, anche se lo stesso testo compare prima
      const i = slide && !slide.contains(dqMarks[dqCur]) ? dqMarks.findIndex(m => slide.contains(m)) : -1;
      if (i >= 0) vaiAOccorrenza(i);
    } else {
      slide?.scrollIntoView({ block: "start" });
      aggiornaIndice();
    }
  } catch (e) {
    body.innerHTML = `<div class="vmsg">Impossibile mostrare le slide: ${esc(e.message)}</div>`;
    $("#v-meta").textContent = "";
  }
}
// Evidenzia i termini nel documento o nel codice
function cercaNelDoc(q, frammento = "") {
  const word = $("#v-code").hidden, body = word ? $("#v-docbody") : $("#v-code .src");
  if (!body) return;
  body.querySelectorAll("mark.dq").forEach(m => m.replaceWith(...m.childNodes));
  body.normalize();
  dqMarks = []; dqCur = -1;
  $("#v-q").dataset.ultima = norm(q);
  const ts = termini(q);
  if (!ts.length) { $("#v-qn").textContent = ""; return; }
  const walker = document.createTreeWalker(body, NodeFilter.SHOW_TEXT);
  const nodi = []; while (walker.nextNode()) nodi.push(walker.currentNode);
  for (const nodo of nodi) {
    const t = norm(nodo.data), range = [];
    ts.forEach(x => { for (let i = t.indexOf(x); i >= 0; i = t.indexOf(x, i + x.length)) range.push([i, i + x.length]); });
    if (!range.length) continue;
    range.sort((a, b) => b[0] - a[0]);  // dal fondo, così gli indici restano validi
    let fine = Infinity;
    for (const [a, b] of range) {
      if (b > fine) continue;  // sovrapposto al precedente
      const r = document.createRange(); r.setStart(nodo, a); r.setEnd(nodo, b);
      const m = document.createElement("mark"); m.className = "dq"; r.surroundContents(m);
      fine = a;
    }
  }
  dqMarks = [...body.querySelectorAll("mark.dq")];
  if (!dqMarks.length) { $("#v-qn").textContent = "Nessun risultato"; return; }
  // aperto da un frammento dei risultati di ricerca: si parte dall'occorrenza in quel punto
  let inizio = 0;
  if (frammento) {
    const nucleo = norm(frammento.replace(/…/g, "")).replace(/\s+/g, " ").trim();
    const i = dqMarks.findIndex(m => {
      const blocco = m.closest("p, li, h1, h2, h3, td, pre");
      return blocco && norm(blocco.textContent).replace(/\s+/g, " ").includes(nucleo);
    });
    if (i >= 0) inizio = i;
  }
  vaiAOccorrenza(inizio);
}
function vaiAOccorrenza(i) {
  if (!dqMarks.length) return;
  dqMarks[dqCur]?.classList.remove("cur");
  dqCur = (i + dqMarks.length) % dqMarks.length;
  const m = dqMarks[dqCur];
  m.classList.add("cur");
  m.scrollIntoView({ block: "center" });
  $("#v-qn").textContent = `${dqCur + 1} di ${dqMarks.length}`;
  if (!$("#v-doc").hidden) aggiornaIndice();
}
// Sezione corrente nell'indice: l'ultimo titolo sopra il bordo superiore
function aggiornaIndice() {
  const body = $("#v-docbody"), top = body.getBoundingClientRect().top + 40;
  let att = null;
  for (const h of body.querySelectorAll("h1[id], h2[id], h3[id]")) { if (h.getBoundingClientRect().top <= top) att = h.id; else break; }
  $("#v-indice").querySelectorAll("a").forEach(a => a.classList.toggle("on", a.dataset.sez === att));
}
let indiceRaf = 0;
$("#v-docbody").addEventListener("scroll", () => { cancelAnimationFrame(indiceRaf); indiceRaf = requestAnimationFrame(aggiornaIndice); });
let vqTimer = null;
$("#v-q").addEventListener("input", () => { clearTimeout(vqTimer); vqTimer = setTimeout(() => cercaNelDoc($("#v-q").value), 150); });
$("#v-q").addEventListener("keydown", e => {
  if (e.key === "Enter") { e.preventDefault(); clearTimeout(vqTimer);
    if (!dqMarks.length || norm($("#v-q").value) !== $("#v-q").dataset.ultima) cercaNelDoc($("#v-q").value);
    else vaiAOccorrenza(dqCur + (e.shiftKey ? -1 : 1)); }
  if (e.key === "Escape" && $("#v-q").value) { e.stopPropagation(); $("#v-q").value = ""; cercaNelDoc(""); }
  else if (e.key === "Escape" && !$("#v-code").hidden) { e.stopPropagation(); $("#v-cerca").hidden = true; $("#v-code").focus(); }
});
