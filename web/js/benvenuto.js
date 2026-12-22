// Primo avvio: scelta della cartella dei dati. Questa pagina non carica gli altri script del portale.

const el = id => document.getElementById(id);
let conferma = false;  // la cartella contiene già altro: il prossimo invio vale come conferma

function mostraErrore(testo) { el("errore").textContent = testo; el("errore").hidden = !testo; }
function azzeraConferma() { conferma = false; el("usa").textContent = "Inizia"; mostraErrore(""); }

async function invia(dati) {
  el("usa").disabled = el("riprova").disabled = true;
  let d;
  try {
    d = await (await fetch("/api/cartella", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(dati) })).json();
  } catch { d = { errore: "Il portale non risponde: controlla che la sua finestra sia aperta" }; }
  if (d.ok) return location.replace("/");
  el("usa").disabled = el("riprova").disabled = false;
  mostraErrore(d.errore);
  if (d.conferma) { conferma = true; el("usa").textContent = "Usa questa cartella"; }
}

el("scegli").addEventListener("submit", e => { e.preventDefault(); invia({ cartella: el("cartella").value, conferma }); });
el("cartella").addEventListener("input", azzeraConferma);
el("riprova").addEventListener("click", () => invia({ riprova: true }));

fetch("/api/cartella").then(r => r.json()).then(d => {
  el("cartella").value = d.motivo === "sparita" ? d.attuale : d.proposta;
  if (d.motivo !== "sparita") return;
  document.title = "Cartella non trovata · Syllabird";
  el("titolo").textContent = "Non trovo più i tuoi dati";
  el("spiega").textContent = `La cartella ${d.attuale} non c'è: forse è stata spostata o rinominata, oppure sta su un disco non collegato. Rimettila al suo posto e premi Riprova, o scrivi dove si trova adesso.`;
  el("riprova").hidden = false;
}).catch(() => mostraErrore("Il portale non risponde: ricarica la pagina"));
