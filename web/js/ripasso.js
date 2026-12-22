// Finestra del ripasso di un appunto: domande con risposta nascosta, riassunto, mappa concettuale.
// Ogni scheda si genera, si salva e si rigenera da sola.
let ripasso = null;  // { path, nome, scheda, inCorso: { scheda: inizio }, ricevuti: { scheda: [caratteri, modello] } }
const NOMI_SCHEDE = { domande: "le domande", riassunto: "il riassunto", mappa: "la mappa concettuale" };

async function apriRipasso(f) {
  if (!(ripasso && ripasso.path === f.path))
    ripasso = { path: f.path, nome: prettify(f.nome), scheda: ripasso ? ripasso.scheda : "domande", inCorso: {}, ricevuti: {} };
  $("#ripasso-titolo-t").textContent = "✨ Ripasso: " + ripasso.nome;
  apriAiuto("ripasso-sc");
  disegnaRipasso();
}

// mtime attuale dell'appunto, per sapere se il risultato salvato vale ancora
const mtimeAppunto = path => (trovaFile(path) || {}).mtime;

function disegnaRipasso() {
  const r = ripasso, scheda = r.scheda, salvato = schedaSalvata(r.path, scheda), inizio = r.inCorso[scheda];
  document.querySelectorAll("#ripasso-schede [data-scheda]").forEach(b => b.setAttribute("aria-pressed", b.dataset.scheda === scheda));
  let corpo;
  if (inizio) {
    const [n, modello] = r.ricevuti[scheda] || [0, modelloAI()];
    corpo = `<div class="vmsg">Generazione in corso… <span id="ripasso-secondi">${Math.round((Date.now() - inizio) / 1000)}</span> s · <span id="ripasso-ricevuti">${n}</span> caratteri ricevuti da <span id="ripasso-modello">${esc(modello)}</span><br><small>Finché i caratteri sono 0 Gemini sta ragionando; se un modello è sovraccarico si passa a un altro</small></div>`;
  } else if (!salvato) corpo = `<div class="ripasso-vuoto"><button class="btn primario" data-genera>✨ Genera ${NOMI_SCHEDE[scheda]}</button>
    <p class="nota-modulo">Il testo dell'appunto viene inviato a Google (Gemini). Con il piano gratuito Google può usarlo per migliorare i suoi prodotti.</p></div>`;
  else corpo = (salvato.mtime === mtimeAppunto(r.path) ? "" : `<div class="ripasso-vecchio">L'appunto è cambiato dopo questa generazione. <button class="btn" data-genera>Rigenera</button></div>`) +
    ({ riassunto: htmlRiassunto, domande: htmlDomande, mappa: htmlMappa })[scheda](salvato.dati);
  $("#ripasso-corpo").innerHTML = corpo;
  $("#ripasso-meta").innerHTML = salvato && !inizio
    ? `Generato il ${fmtDate(salvato.quando / 1000)} con ${esc(salvato.modello)} · <button class="link" data-genera>Rigenera</button>` : "";
}

async function generaSchedaAperta() {
  const r = ripasso, scheda = r && r.scheda;
  if (!r || r.inCorso[scheda]) return;
  const inizio = r.inCorso[scheda] = Date.now(); r.ricevuti[scheda] = null; disegnaRipasso();
  const visibile = () => ripasso === r && r.scheda === scheda && $("#ripasso-secondi");
  const orologio = setInterval(() => { if (visibile()) $("#ripasso-secondi").textContent = Math.round((Date.now() - inizio) / 1000); }, 1000);
  try {
    const t = await fetch("/api/testo-appunto?p=" + encodeURIComponent(r.path)).then(x => x.json());
    if (t.errore) throw new Error(t.errore);
    if (!t.testo.trim()) throw new Error("L'appunto è vuoto");
    const { dati, modello } = await generaScheda(scheda, t.testo, (n, modello) => {
      r.ricevuti[scheda] = [n, modello];
      if (visibile()) { $("#ripasso-ricevuti").textContent = n; $("#ripasso-modello").textContent = modello; }
    });
    salvaScheda(r.path, scheda, { mtime: t.mtime, modello, quando: Date.now(), dati });
    if (t.testo.length > MAX_TESTO_AI) toast("Appunto molto lungo: è stata usata solo la prima parte", true);
  } catch (e) {
    toast(e.message, true);
  } finally {
    clearInterval(orologio); delete r.inCorso[scheda];
    if (ripasso === r && r.scheda === scheda) disegnaRipasso();
  }
}

const comeLista = x => Array.isArray(x) ? x : [];
function htmlRiassunto(sezioni) {
  const punti = elenco => `<ul class="ripasso-punti md">${comeLista(elenco).map(p => `<li>${mdInline(String(p))}</li>`).join("")}</ul>`;
  sezioni = comeLista(sezioni);
  if (sezioni.some(x => typeof x === "string")) return punti(sezioni);  // riassunti generati prima delle sezioni
  return sezioni.map(x => `<h3 class="ripasso-argomento">${mdInline(String(x.argomento))}</h3>${punti(x.punti)}`).join("");
}
function htmlDomande(domande) {
  return `<p class="nota-modulo">Prova a rispondere, poi clicca sulla domanda per vedere la risposta.</p>
    <ol class="ripasso-domande md">${comeLista(domande).map(d => `<li><details><summary>${mdInline(String(d.domanda))}</summary><p>${mdInline(String(d.risposta))}</p></details></li>`).join("")}</ol>`;
}

// Larghezza e altezza di un testo della mappa: le formule non si possono stimare dal numero di caratteri
function misuraNodo(html, centro) {
  const d = document.createElement("div");
  d.className = "nodo md misura" + (centro ? " centro" : ""); d.innerHTML = `<span>${html}</span>`;
  const mappa = $("#ripasso-corpo").appendChild(Object.assign(document.createElement("div"), { className: "mappa" }));
  mappa.append(d);
  const r = d.getBoundingClientRect();
  mappa.remove();
  return { w: Math.min(280, Math.ceil(r.width) + 2), h: Math.ceil(r.height) };
}

// Mappa concettuale: albero da sinistra a destra (centro, rami, dettagli). I riquadri sono HTML sopra le linee SVG
function htmlMappa(m) {
  m = m || {};
  const voce = (t, centro = false) => { const html = mdInline(String(t)); return { testo: String(t), html, ...misuraNodo(html, centro) }; };
  const rami = comeLista(m.rami).map(r => ({ concetto: voce(r.concetto), dettagli: comeLista(r.dettagli).map(voce) }));
  const radice = voce(m.centro || "Appunto", true);
  const ALTEZZA = Math.max(radice.h, ...rami.flatMap(r => [r.concetto, ...r.dettagli]).map(v => v.h)), RIGA = ALTEZZA + 10, SPAZIO = 56;
  const nodo = (x, y, { testo, html, w }, colore, centro = false) =>
    `<div class="nodo md${centro ? " centro" : ""}" title="${esc(testo)}" style="left:${x}px;top:${y - ALTEZZA / 2}px;width:${w}px;height:${ALTEZZA}px;--c:${colore}"><span>${html}</span></div>`;
  const curva = (x1, y1, x2, y2, colore) => `<path d="M${x1} ${y1} C${(x1 + x2) / 2} ${y1}, ${(x1 + x2) / 2} ${y2}, ${x2} ${y2}" fill="none" stroke="${colore}" stroke-width="1.5" opacity=".7"/>`;
  const w0 = radice.w, w1 = Math.max(0, ...rami.map(r => r.concetto.w));
  const x0 = 10, x1 = x0 + w0 + SPAZIO, x2 = x1 + w1 + SPAZIO;
  let riga = 0, linee = "", nodi = "", y1s = [], w2 = 0;
  rami.forEach((r, i) => {
    const colore = PALETTE[i % PALETTE.length], righe = Math.max(1, r.dettagli.length);
    const yr = 20 + (riga + (righe - 1) / 2) * RIGA + ALTEZZA / 2;
    r.dettagli.forEach((d, j) => {
      const y = 20 + (riga + j) * RIGA + ALTEZZA / 2;
      w2 = Math.max(w2, d.w); nodi += nodo(x2, y, d, colore); linee += curva(x1 + r.concetto.w, yr, x2, y, colore);
    });
    nodi += nodo(x1, yr, r.concetto, colore); y1s.push(yr); riga += righe;
  });
  const y0 = y1s.length ? (y1s[0] + y1s[y1s.length - 1]) / 2 : 20 + ALTEZZA / 2;
  rami.forEach((r, i) => linee += curva(x0 + w0, y0, x1, y1s[i], PALETTE[i % PALETTE.length]));
  nodi += nodo(x0, y0, radice, "var(--accent)", true);
  const W = x2 + w2 + 10, H = Math.max(riga, 1) * RIGA + 30;
  return `<div class="mappa" role="group" aria-label="Mappa concettuale"><svg width="${W}" height="${H}" aria-hidden="true">${linee}</svg>${nodi}</div>`;
}

$("#ripasso-sc").addEventListener("click", e => {
  const scheda = e.target.closest("[data-scheda]");
  if (scheda && ripasso) { ripasso.scheda = scheda.dataset.scheda; disegnaRipasso(); }
  if (e.target.closest("[data-genera]")) generaSchedaAperta();
});
