// Dati dal server: albero dei file, materie, versioni.

const stesso = (a, b) => a.toLocaleLowerCase() === b.toLocaleLowerCase();
let ANNI = [], SEMESTRI = [];
const canonico = (v, elenco) => elenco.find(x => stesso(x, v || "")) || null;
const etichetta = (v, elenco, cosa) => { const i = elenco.indexOf(v); return i >= 0 ? `${i + 1}° ${cosa}` : v; };
const etichettaAnno = a => etichetta(a, ANNI, "anno"), etichettaSemestre = s => etichetta(s, SEMESTRI, "semestre");
// Anni e semestri fuori elenco (cartelle con altri nomi) vanno in fondo
const posto = (v, elenco) => { const i = elenco.indexOf(v); return i >= 0 ? i : elenco.length; };
let tutteMaterie = [];  // anche le nascoste
let noteDaFare = {};    // percorso materia -> caselle non spuntate in Note.md
let libretto = { impostazioni: { lode: 30, base: 110, cfu_laurea: 180 }, esami: [] };
function buildMaterie(root) {
  noteDaFare = root.note_da_fare || {};
  // Materia = cartella Anno/Semestre/Materia oppure voce di materie.json, anche senza cartella.
  // Anno e semestre vengono da materie.json se ci sono, altrimenti dalle cartelle.
  ANNI = root.anni || []; SEMESTRI = root.semestri || [];
  const config = root.config_materie || {};
  const trovate = [];
  root.cartelle.forEach(anno => anno.cartelle.forEach(sem => sem.cartelle.forEach(m => trovate.push(m))));
  const percorsi = new Set(trovate.map(m => m.path));
  Object.keys(config).filter(p => !percorsi.has(p)).forEach(p => trovate.push({ nome: p.split("/")[2], path: p, files: [], cartelle: [] }));
  const out = trovate.map((m, pos) => {
    const c = config[m.path] || {}, [annoC, semC] = m.path.split("/");
    // Il colore automatico dipende dalla posizione tra tutte le materie (anche nascoste),
    // così nascondere una materia non cambia il colore delle altre
    return { ...m, cartella: m.nome, nome: c.nome || m.nome,
      anno: c.anno || canonico(annoC, ANNI) || annoC, semestre: c.semestre || canonico(semC, SEMESTRI) || semC,
      color: c.colore || PALETTE[pos % PALETTE.length], colore: c.colore || null, ordine: c.ordine ?? Infinity,
      cfu: c.cfu, docente: c.docente, nascosta: !!c.nascosta, pos, scadenze: c.scadenze || [], repo: c.repo || [],
      prog: (root.avanzamento || {})[m.path] || null, avanzamento: ((root.avanzamento || {})[m.path] || {}).percentuale,
      prep: ((root.studio || {}).preparazione || {})[m.path] || {} };
  });
  const chiave = m => [posto(m.anno, ANNI), m.anno, posto(m.semestre, SEMESTRI), m.semestre];
  tutteMaterie = out.sort((a, b) => {
    const x = chiave(a), y = chiave(b);
    return x[0] - y[0] || x[1].localeCompare(y[1]) || x[2] - y[2] || x[3].localeCompare(y[3]) || a.ordine - b.ordine || a.pos - b.pos;
  });
  return tutteMaterie.filter(m => !m.nascosta);
}

async function ricarica() { firmaDati = null; await carica(); }

function erroreCaricamento(e) {
  const motivo = e instanceof TypeError ? "Il portale non risponde: controlla che sia ancora avviato" : "Impossibile leggere l'elenco dei file" + (e.message ? ": " + e.message : "");
  if (albero) return toast(motivo, true);  // restano i dati già caricati
  $("#main").innerHTML = `<div class="empty"><p>${esc(motivo)}</p><button class="btn primario" id="riprova-carica">Riprova</button></div>`;
  $("#riprova-carica").addEventListener("click", carica);
}

// Il browser invia "focus" anche mentre la pagina si carica: si ridisegna solo se i dati sono cambiati,
// altrimenti il secondo disegno sostituirebbe i cerchi animati con quelli già pieni
let firmaDati = null;
async function carica() {
  aggiornaGit();
  let a, v;
  try {
    [a, v] = await Promise.all([
      fetch("/api/albero").then(async r => { if (!r.ok) throw new Error((await r.json()).errore); return r.json(); }),
      fetch("/api/versioni").then(r => r.json()).catch(() => null),
    ]);
  } catch (e) { return erroreCaricamento(e); }
  const firma = JSON.stringify([a, v]);
  if (firma === firmaDati) return;
  firmaDati = firma;
  albero = a; versioni = v;
  materie = buildMaterie(albero);
  if (albero.libretto) libretto = albero.libretto;
  avvisi = [...(albero.avvisi || []), ...((versioni && versioni.avvisi) || [])];
  render(); renderNovita();
}
