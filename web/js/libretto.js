// Libretto: esiti degli esami, medie, base di laurea e simulazione «se prendo X in…».
const simulati = {};  // chiave esame -> voto ipotetico ("18".."30", "30L"); non si salva e si svuota uscendo dal libretto
const azzeraSimulazione = () => Object.keys(simulati).forEach(k => delete simulati[k]);

const chiaveEsame = e => e.materia ? "m:" + e.materia : "n:" + e.nome.toLowerCase();
const numIt = (x, cifre = 2) => x.toLocaleString("it-IT", { minimumFractionDigits: cifre, maximumFractionDigits: cifre });
const testoVoto = e => e.idoneita ? "Idoneo" : e.voto === 30 && e.lode ? "30 e lode" : String(e.voto);
const valoreVoto = (voto, lode) => voto === 30 && lode ? libretto.impostazioni.lode : voto;

// Righe del libretto: le materie visibili (date o da dare), gli esiti di materie nascoste o tolte, gli esami fuori dal portale
function righeLibretto() {
  const esiti = Object.fromEntries(libretto.esami.map(e => [chiaveEsame(e), e]));
  const riga = (chiave, nome, colore, cfuMateria) => {
    const esito = esiti[chiave];
    return { chiave, nome, colore, esito, cfu: esito && esito.cfu != null ? esito.cfu : cfuMateria };
  };
  const righe = materie.map(m => riga("m:" + m.path, m.nome, m.color, m.cfu));
  libretto.esami.filter(e => !righe.some(r => r.chiave === chiaveEsame(e))).forEach(e => {
    const m = e.materia && tutteMaterie.find(x => x.path === e.materia);
    righe.push(riga(chiaveEsame(e), e.nome || (m ? m.nome : e.materia.split("/").pop()), m ? m.color : "var(--muted)", m && m.cfu));
  });
  return righe.sort((a, b) => !!b.esito - !!a.esito || (a.esito && b.esito ? (a.esito.data || "").localeCompare(b.esito.data || "") : 0));
}

// Medie e base sugli esami con voto (anche simulati se con = true); le idoneità contano solo nei CFU
function calcolaLibretto(righe, con) {
  let somma = 0, n = 0, pesata = 0, cfuPesati = 0, cfu = 0, senzaCfu = 0;
  righe.forEach(r => {
    const sim = con && !r.esito && simulati[r.chiave], e = r.esito || (sim && { voto: parseInt(sim), lode: sim === "30L" });
    if (!e) return;
    if (r.cfu) cfu += r.cfu;
    if (e.idoneita) return;
    const v = valoreVoto(e.voto, e.lode);
    somma += v; n++;
    if (r.cfu) { pesata += v * r.cfu; cfuPesati += r.cfu; } else senzaCfu++;
  });
  const ponderata = cfuPesati ? pesata / cfuPesati : null;
  return { aritmetica: n ? somma / n : null, ponderata, base: ponderata == null ? null : ponderata * libretto.impostazioni.base / 30, cfu, esami: n, senzaCfu };
}

function riquadroDato(titolo, oggi, sim, fmt, nota = "") {
  const diff = sim != null && oggi != null ? sim - oggi : null;
  const mostra = sim != null && (oggi == null || Math.abs(diff) > 1e-9);
  return `<div class="lib-dato${mostra ? " simulato" : ""}"><span class="titolo">${titolo}</span>
    <b>${mostra ? fmt(sim) : oggi == null ? "-" : fmt(oggi)}</b>
    ${mostra ? `<span class="delta ${diff > 0 ? "su" : diff < 0 ? "giu" : ""}">oggi ${oggi == null ? "-" : fmt(oggi)}${diff ? ` · ${diff > 0 ? "+" : ""}${numIt(diff)}` : ""}</span>` : nota ? `<span class="nota">${nota}</span>` : ""}</div>`;
}

function renderLibretto() {
  const imp = libretto.impostazioni, righe = righeLibretto(), oggi = calcolaLibretto(righe, false);
  const conSim = Object.keys(simulati).length ? calcolaLibretto(righe, true) : null, s = conSim || {};
  const opzioniVoto = scelto => `<option value="">se prendo…</option>` +
    Array.from({ length: 13 }, (_, i) => 18 + i).map(v => `<option${String(v) === scelto ? " selected" : ""}>${v}</option>`).join("") +
    `<option value="30L"${scelto === "30L" ? " selected" : ""}>30 e lode</option>`;
  const cfuTot = s.cfu != null ? s.cfu : oggi.cfu, pctLaurea = imp.cfu_laurea ? Math.min(100, 100 * cfuTot / imp.cfu_laurea) : 0;
  const riga = r => {
    const e = r.esito, data = e && e.data ? dataLocale(e.data).toLocaleDateString("it-IT", { day: "numeric", month: "short", year: "numeric" }) : "";
    return `<div class="lib-riga${e ? " dato" : ""}">
      <span class="nome"><span class="dot" style="background:${r.colore}"></span>${esc(r.nome)}</span>
      <span class="cfu">${r.cfu ? r.cfu + " CFU" : `<span class="manca" title="Aggiungi i CFU della materia (Modifica) o dell'esame">CFU?</span>`}</span>
      <span class="esito">${e ? `<span class="voto${e.lode ? " lode" : ""}${e.idoneita ? " idoneo" : ""}">${testoVoto(e)}</span><small>${esc(data)}</small>`
        : `<select class="simula" data-simula="${esc(r.chiave)}" aria-label="Voto ipotetico per ${esc(r.nome)}">${opzioniVoto(simulati[r.chiave] || "")}</select>`}</span>
      <span class="azioni"><button class="btn" data-esame="${esc(r.chiave)}">${e ? ICON_EDIT : "✓ Registra"}</button>
        ${e ? `<button class="icon-btn" data-togli-esame="${esc(r.chiave)}" title="Togli l'esito">${ICON_CESTINO}</button>` : ""}</span></div>`;
  };
  const dati = righe.filter(r => r.esito), daDare = righe.filter(r => !r.esito);
  $("#main").innerHTML = `<div class="head"><div><div class="crumb">${oggi.esami} ${oggi.esami === 1 ? "esame" : "esami"} con voto · ${oggi.cfu} CFU</div><h1>🎓 Libretto</h1></div>
    <div class="actions"><button class="btn" data-esame="">${ICON_PIU} Esame fuori dal portale</button>
      <button class="btn" data-impostazioni-libretto title="Valore della lode, base di laurea, CFU della laurea" aria-label="Impostazioni del libretto">⚙️</button></div></div>
    <div class="lib-riepilogo">
      ${riquadroDato("Media ponderata", oggi.ponderata, s.ponderata, numIt, "pesata sui CFU")}
      ${riquadroDato("Media aritmetica", oggi.aritmetica, s.aritmetica, numIt)}
      ${riquadroDato(`Base di laurea (su ${imp.base})`, oggi.base, s.base, numIt, `media ponderata × ${imp.base} / 30`)}
      <div class="lib-dato${conSim && s.cfu !== oggi.cfu ? " simulato" : ""}"><span class="titolo">CFU conseguiti</span><b>${cfuTot}${imp.cfu_laurea ? `<small> / ${imp.cfu_laurea}</small>` : ""}</b>
        ${conSim && s.cfu !== oggi.cfu ? `<span class="delta su">oggi ${oggi.cfu} · +${s.cfu - oggi.cfu}</span>` : ""}
        ${imp.cfu_laurea ? `<span class="barra-laurea"><i style="width:${pctLaurea}%"></i></span>` : ""}</div>
    </div>
    ${(conSim ? conSim.senzaCfu : oggi.senzaCfu) ? `<div class="lib-avviso">Alcuni esami non hanno i CFU: contano nella media aritmetica ma non in quella ponderata.</div>` : ""}
    ${conSim ? `<div class="lib-simulazione">🔮 Simulazione attiva: i valori in evidenza includono i voti ipotetici. <button class="link" data-azzera-simulazione>Azzera</button></div>` : ""}
    <h2 class="title">Esami sostenuti</h2><section class="block"><div class="body">${dati.map(riga).join("") || `<div class="scad-vuoto">Nessun esito registrato: premi <b>✓ Registra</b> su un esame qui sotto.</div>`}</div></section>
    <h2 class="title">Da sostenere</h2><section class="block"><div class="body">${daDare.map(riga).join("") || `<div class="scad-vuoto">Nessun esame da sostenere 🎉</div>`}</div></section>
    <p class="lib-nota">Scegli «se prendo…» accanto a un esame da sostenere per vedere come cambierebbero media e base. La simulazione non viene salvata.</p>`;
}

// Modulo di un esito: per una materia del portale, oppure un esame fuori dal portale (chiave "" = nuovo)
let esameAperto = null;
function apriEsame(chiave) {
  const f = $("#esame-form"), r = righeLibretto().find(x => x.chiave === chiave), e = r && r.esito, fuori = !chiave || chiave.startsWith("n:");
  esameAperto = { chiave, materia: chiave && chiave.startsWith("m:") ? chiave.slice(2) : null };
  $("#esame-titolo-t").textContent = fuori && !e ? "Esame fuori dal portale" : r ? r.nome : "";
  $("#esame-nome").hidden = !fuori;
  f.nome.value = e && e.nome || "";
  f.voto.value = e ? (e.idoneita ? "idoneo" : e.voto === 30 && e.lode ? "30L" : String(e.voto)) : simulati[chiave] || "";
  f.data.value = e && e.data || oggiISO(); f.data.max = oggiISO();
  f.cfu.value = r && r.cfu != null ? r.cfu : "";
  erroreEsame("");
  apriAiuto("esame-sc");
  (fuori && !e ? f.nome : f.voto).focus();
}
function erroreEsame(msg) { $("#esame-errore").textContent = msg; $("#esame-errore").hidden = !msg; }

async function salvaLibretto(dati) {
  const d = await postJSON("/api/libretto", dati);
  if (d.ok) { libretto = d.libretto; render(); }
  return d;
}
$("#esame-form").addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target, a = esameAperto;
  if (!f.voto.value) return erroreEsame("Scegli il voto");
  const esame = { data: f.data.value, cfu: f.cfu.value ? +f.cfu.value : null,
    ...(f.voto.value === "idoneo" ? { idoneita: true } : { voto: parseInt(f.voto.value), lode: f.voto.value === "30L" }),
    ...(a.materia ? { materia: a.materia } : { nome: f.nome.value.trim() }) };
  if (!a.materia && !esame.nome) return erroreEsame("Scrivi il nome dell'esame");
  $("#esame-invia").disabled = true;
  const d = await salvaLibretto({ azione: "salva", esame, prima: a.chiave || null });
  $("#esame-invia").disabled = false;
  if (!d.ok) return erroreEsame(d.errore || "Salvataggio non riuscito");
  delete simulati[chiaveEsame(esame)];
  chiudiAiuto(false); render();
  toast("Esito registrato");
});

async function togliEsame(chiave) {
  const r = righeLibretto().find(x => x.chiave === chiave);
  const ok = await chiedi({ titolo: "Togliere l'esito?", testo: `<b>${esc(r.nome)}</b>: ${esc(testoVoto(r.esito))}. L'esame torna tra quelli da sostenere.`,
    pulsanti: [{ valore: "togli", testo: `${ICON_CESTINO} Togli`, classe: "btn pericolo pieno" }] });
  if (ok === "togli" && (await salvaLibretto({ azione: "elimina", chiave })).ok) toast("Esito tolto");
}

function apriImpostazioniLibretto() {
  const f = $("#libretto-imp-form"), imp = libretto.impostazioni;
  f.lode.value = imp.lode; f.base.value = imp.base; f.cfu_laurea.value = imp.cfu_laurea || "";
  $("#libretto-imp-errore").hidden = true;
  apriAiuto("libretto-imp-sc");
}
$("#libretto-imp-form").addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target, d = await salvaLibretto({ azione: "impostazioni", impostazioni: { lode: +f.lode.value, base: +f.base.value, cfu_laurea: f.cfu_laurea.value ? +f.cfu_laurea.value : null } });
  if (!d.ok) { $("#libretto-imp-errore").textContent = d.errore; $("#libretto-imp-errore").hidden = false; return; }
  chiudiAiuto(false); toast("Impostazioni del libretto salvate");
});

$("#main").addEventListener("click", e => {
  const es = e.target.closest("[data-esame]"), togli = e.target.closest("[data-togli-esame]");
  if (es) apriEsame(es.dataset.esame);
  else if (togli) togliEsame(togli.dataset.togliEsame);
  else if (e.target.closest("[data-impostazioni-libretto]")) apriImpostazioniLibretto();
  else if (e.target.closest("[data-azzera-simulazione]")) { azzeraSimulazione(); render(); }
});
$("#main").addEventListener("change", e => {
  const s = e.target.closest("[data-simula]");
  if (!s) return;
  if (s.value) simulati[s.dataset.simula] = s.value; else delete simulati[s.dataset.simula];
  render();
});

// Esito di una materia, per l'intestazione della sua pagina
function esitoMateria(m) {
  const e = libretto.esami.find(x => x.materia === m.path);
  return e ? `✓ ${testoVoto(e)}${e.data ? " il " + dataLocale(e.data).toLocaleDateString("it-IT", { day: "numeric", month: "short", year: "numeric" }) : ""}` : "";
}
