// Ripasso con l'AI (Gemini): chiave, chiamata al modello e risultati salvati nel browser.
// La chiamata parte dalla pagina: la chiave resta in localStorage e va solo a Google.
const API_GEMINI = "https://generativelanguage.googleapis.com/v1beta";
const MAX_TESTO_AI = 120000;  // caratteri inviati al modello: oltre, gli appunti vengono tagliati
const ATTESA_MAX_AI = 180;    // secondi
const MAX_OUTPUT_AI = 16384;  // token: ferma una risposta che si ripete all'infinito
const ATTESA_TESTO_AI = 20;   // secondi senza testo: il modello è bloccato e si passa a un altro
const chiaveAI = () => localStorage.getItem("ai-chiave") || "";
const modelloAI = () => localStorage.getItem("ai-modello") || "";

// Risposta di Gemini se va a buon fine, altrimenti un errore con un messaggio chiaro
async function richiestaGemini(percorso, corpo, signal = AbortSignal.timeout(ATTESA_MAX_AI * 1000)) {
  let r;
  try {
    r = await fetch(API_GEMINI + percorso, { method: corpo ? "POST" : "GET", signal,
      headers: { "x-goog-api-key": chiaveAI(), "Content-Type": "application/json" }, body: corpo && JSON.stringify(corpo) });
  } catch (e) { throw erroreRete(e); }
  if (r.ok) return r;
  const d = await r.json().catch(() => ({}));
  const msg = (d.error && d.error.message) || "";
  if (r.status === 429) throw new Error("Limite di richieste gratuite di Gemini raggiunto: riprova più tardi");
  if ((r.status === 400 && /api key/i.test(msg)) || r.status === 401 || r.status === 403) throw new Error("Chiave Gemini non valida o senza accesso all'API");
  if (r.status === 404) throw new Error(`Modello "${modelloAI()}" non disponibile: scegline un altro nelle impostazioni`);
  if (r.status === 503) throw sovraccarico();
  throw new Error(`Gemini ha risposto con un errore (${r.status})${msg ? ": " + msg : ""}`);
}
const sovraccarico = () => Object.assign(new Error("Tutti i modelli Gemini sono sovraccarichi in questo momento: riprova tra qualche minuto"), { sovraccarico: true });
const erroreRete = e => e.name === "Bloccato" ? sovraccarico() : new Error(e.name === "TimeoutError"
  ? `Gemini non ha finito in ${ATTESA_MAX_AI / 60} minuti: riprova, o scegli un modello più veloce (es. Flash-Lite)`
  : "Gemini non raggiungibile: controlla la connessione");
const chiamaGemini = async (percorso, corpo) => (await richiestaGemini(percorso, corpo)).json();

// Modelli Flash disponibili per la chiave (veloci ed economici), per non legare il codice a un nome
async function modelliGemini() {
  const d = await chiamaGemini("/models?pageSize=200");
  return (d.models || []).filter(m => (m.supportedGenerationMethods || []).includes("generateContent") && /flash/i.test(m.name))
    .map(m => m.name.replace(/^models\//, "")).sort().reverse();
}
// Modelli di riserva quando quello scelto è sovraccarico: prima i Lite, i meno contesi
async function modelliRiserva() {
  const elenco = JSON.parse(localStorage.getItem("ai-modelli") || "null") || await modelliGemini().catch(() => []);
  localStorage.setItem("ai-modelli", JSON.stringify(elenco));
  return elenco.filter(m => m !== modelloAI() && !/image|tts|live|audio|exp/i.test(m)).sort((a, b) => /lite/.test(b) - /lite/.test(a));
}
// Di base un Lite: abbastanza bravo per il ripasso e molto meno conteso dei Flash pieni, che spesso sono sovraccarichi
const modelloPreferito = elenco => elenco.find(m => m === "gemini-flash-lite-latest")
  || elenco.find(m => /lite/i.test(m) && !/image|tts|live|audio|preview|exp/i.test(m)) || elenco.find(m => m === "gemini-flash-latest") || elenco[0];

// Una richiesta per scheda: risposte più corte e veloci, e ogni scheda si rigenera da sola
const lista = (items, max) => ({ type: "ARRAY", maxItems: max, items });
const oggetto = proprieta => ({ type: "OBJECT", required: Object.keys(proprieta), properties: proprieta });
const TESTO = { type: "STRING" };
const SCHEDE_AI = {
  riassunto: {
    schema: lista(oggetto({ argomento: TESTO, punti: lista(TESTO, 10) }), 15),
    istruzioni: "un riassunto completo, diviso per argomenti nell'ordine degli appunti, senza saltarne nessuno. Per ogni argomento da 3 a 8 punti di una o due frasi, con definizioni, formule, proprietà e teoremi importanti.",
  },
  domande: {
    schema: lista(oggetto({ domanda: TESTO, risposta: TESTO }), 15),
    istruzioni: "da 8 a 12 domande di verifica, dalle più semplici alle più difficili, ognuna con una risposta breve e corretta.",
  },
  mappa: {
    schema: oggetto({ centro: TESTO, rami: lista(oggetto({ concetto: TESTO, dettagli: lista(TESTO, 6) }), 8) }),
    istruzioni: "una mappa concettuale con un concetto centrale, da 4 a 7 rami e per ogni ramo da 2 a 5 dettagli; ogni voce al massimo 6 parole.",
  },
};
const istruzioniAI = scheda => `Sei un tutor universitario. Dagli appunti che seguono prepara, in italiano e usando solo quello che c'è negli appunti, ${SCHEDE_AI[scheda].istruzioni}
Le formule si scrivono in LaTeX tra $...$.`;

// Prova il modello scelto e, se è sovraccarico, quelli di riserva. avanzamento(caratteri, modello) aggiorna la finestra.
async function generaScheda(scheda, testo, avanzamento) {
  const modelli = [modelloAI(), ...await modelliRiserva()];
  for (const modello of modelli) {
    avanzamento(0, modello);
    try { return { dati: await generaCon(modello, scheda, testo, avanzamento), modello }; }
    catch (e) { if (!e.sovraccarico) throw e; }
  }
  throw sovraccarico();
}

// Risposta in streaming, per mostrare l'avanzamento. Ragionamento basso: il livello predefinito (alto)
// può durare minuti. I modelli che non conoscono thinkingLevel rispondono 400: si riprova senza.
async function generaCon(modello, scheda, testo, avanzamento) {
  const corpo = pensiero => ({
    contents: [{ role: "user", parts: [{ text: istruzioniAI(scheda) + "\n\nAPPUNTI:\n" + testo.slice(0, MAX_TESTO_AI) }] }],
    generationConfig: { responseMimeType: "application/json", responseSchema: SCHEDE_AI[scheda].schema, maxOutputTokens: MAX_OUTPUT_AI,
      ...(pensiero && { thinkingConfig: { thinkingLevel: "low" } }) },
  });
  const stop = new AbortController(), ferma = nome => () => stop.abort(new DOMException(nome, nome));
  const totale = setTimeout(ferma("TimeoutError"), ATTESA_MAX_AI * 1000);
  let bloccato = setTimeout(ferma("Bloccato"), ATTESA_TESTO_AI * 1000);
  const percorso = `/models/${encodeURIComponent(modello)}:streamGenerateContent?alt=sse`;
  let json = "", fine = "", resto = "";
  try {
    const r = await richiestaGemini(percorso, corpo(true), stop.signal)
      .catch(e => /thinking/i.test(e.message) ? richiestaGemini(percorso, corpo(false), stop.signal) : Promise.reject(e));
    const leggi = r.body.pipeThrough(new TextDecoderStream()).getReader();
    for (;;) {
      const { value, done } = await leggi.read().catch(() => Promise.reject(erroreRete(stop.signal.reason || {})));
      if (done) break;
      const righe = (resto + value).split("\n");
      resto = righe.pop();
      for (const riga of righe.filter(x => x.startsWith("data:"))) {
        const d = JSON.parse(riga.slice(5)), c = (d.candidates || [])[0] || {};
        json += ((c.content || {}).parts || []).filter(p => !p.thought).map(p => p.text || "").join("");
        fine = c.finishReason || (d.promptFeedback || {}).blockReason || fine;
      }
      if (json) clearTimeout(bloccato);
      avanzamento(json.length, modello);
    }
  } finally { clearTimeout(totale); clearTimeout(bloccato); }
  if (fine === "MAX_TOKENS") throw new Error("Gemini si è ripetuto senza finire la risposta: riprova, o scegli un altro modello");
  if (fine && fine !== "STOP") throw new Error(`Gemini ha interrotto la risposta (${fine})`);
  try { return JSON.parse(json); }
  catch { throw new Error("Gemini non ha restituito un risultato valido: riprova"); }
}

// Risultati in localStorage, per scheda e percorso: valgono finché l'appunto ha la stessa data di modifica.
// I ripassi generati prima delle schede separate ("ai:<percorso>", tutte insieme) si leggono ancora.
function schedaSalvata(path, scheda) {
  try {
    const v = JSON.parse(localStorage.getItem(`ai:${scheda}:${path}`));
    if (v) return v;
    const vecchio = JSON.parse(localStorage.getItem("ai:" + path));
    return vecchio && vecchio.risultato && vecchio.risultato[scheda] ? { ...vecchio, dati: vecchio.risultato[scheda] } : null;
  } catch { return null; }
}
function salvaScheda(path, scheda, voce) {
  try { localStorage.setItem(`ai:${scheda}:${path}`, JSON.stringify(voce)); }
  catch { toast("Spazio del browser esaurito: il risultato non è stato salvato", true); }
}

// Impostazioni: chiave e modello
async function apriImpostazioniAI() {
  const f = $("#ai-form");
  f.chiave.value = chiaveAI();
  f.modello.innerHTML = modelloAI() ? `<option>${esc(modelloAI())}</option>` : `<option value="">Scelto in automatico</option>`;
  $("#ai-rimuovi").hidden = !chiaveAI(); erroreAI("");
  chiudiMenu(); apriAiuto("ai-sc");
  f.chiave.focus();
  if (chiaveAI()) {
    try {
      const elenco = await modelliGemini();
      f.modello.innerHTML = elenco.map(m => `<option${m === modelloAI() ? " selected" : ""}>${esc(m)}</option>`).join("");
    } catch (e) { erroreAI(e.message); }
  }
}
function erroreAI(msg) { $("#ai-errore").textContent = msg; $("#ai-errore").hidden = !msg; }

$("#ai-form").addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target, chiave = f.chiave.value.trim(), prima = [chiaveAI(), modelloAI()];
  if (!chiave) return erroreAI("Incolla la chiave di Gemini");
  localStorage.setItem("ai-chiave", chiave);
  $("#ai-salva").disabled = true;
  try {
    const elenco = await modelliGemini();  // verifica anche che la chiave funzioni
    if (!elenco.length) throw new Error("Nessun modello Gemini Flash disponibile per questa chiave");
    localStorage.setItem("ai-modello", elenco.includes(f.modello.value) ? f.modello.value : modelloPreferito(elenco));
    localStorage.setItem("ai-modelli", JSON.stringify(elenco));
    chiudiAiuto(false);
    toast(`Ripasso con l'AI attivo (${modelloAI()})`);
    aggiornaPulsantiAI();
  } catch (err) {
    prima[0] ? localStorage.setItem("ai-chiave", prima[0]) : localStorage.removeItem("ai-chiave");
    erroreAI(err.message);
  } finally { $("#ai-salva").disabled = false; }
});
$("#ai-rimuovi").addEventListener("click", () => {
  ["ai-chiave", "ai-modello", "ai-modelli"].forEach(k => localStorage.removeItem(k));
  chiudiAiuto(false); toast("Chiave di Gemini rimossa"); aggiornaPulsantiAI();
});
$("#ai-btn").addEventListener("click", apriImpostazioniAI);

// Il pulsante del ripasso compare solo con una chiave, sugli appunti Word e Markdown della repo
function aggiornaPulsantiAI() {
  const b = $("#viewer [data-v=ripasso]");
  b.hidden = !(chiaveAI() && vFile && !vFile.remoto && (isDocx(vFile) || vFile.ext.toLowerCase() === "md"));
  $("#ai-btn").classList.toggle("attivo", !!chiaveAI());
}

aggiornaPulsantiAI();
