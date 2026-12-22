// Scadenze verso i calendari: link «Aggiungi a Google Calendar» e file .ics con le scadenze future.
// Tutto nella pagina, senza server.
const DURATA_EVENTO = 2;  // ore, per le scadenze con l'ora
// Promemoria: una settimana e un giorno prima; per gli eventi di tutto il giorno alle 9 del giorno prima
const PROMEMORIA = { conOra: ["-P7D", "-P1D"], tuttoIlGiorno: ["-P6DT15H", "-PT15H"] };

const giornoCompatto = d => `${d.getFullYear()}${due(d.getMonth() + 1)}${due(d.getDate())}`;
const oraCompatta = d => `${giornoCompatto(d)}T${due(d.getHours())}${due(d.getMinutes())}00`;
const titoloEvento = s => `${NOMI_SCADENZA[s.tipo]} - ${s.m.nome}`;

// Inizio e fine nel formato di Google e di iCalendar: AAAAMMGG (tutto il giorno, fine esclusa)
// oppure AAAAMMGGTHHMMSS nell'ora locale
function inizioFine(s) {
  const d = dataLocale(s.data);
  if (!s.ora) { const dopo = new Date(d); dopo.setDate(d.getDate() + 1); return { tuttoIlGiorno: true, inizio: giornoCompatto(d), fine: giornoCompatto(dopo) }; }
  const [h, min] = s.ora.split(":").map(Number);
  d.setHours(h, min);
  return { tuttoIlGiorno: false, inizio: oraCompatta(d), fine: oraCompatta(new Date(d.getTime() + DURATA_EVENTO * 3600000)) };
}

function linkGoogle(s) {
  const t = inizioFine(s), p = new URLSearchParams({ action: "TEMPLATE", text: titoloEvento(s), dates: t.inizio + "/" + t.fine });
  if (s.note) p.set("details", s.note);
  if (!t.tuttoIlGiorno) p.set("ctz", Intl.DateTimeFormat().resolvedOptions().timeZone);
  return "https://calendar.google.com/calendar/render?" + p;
}

// File .ics (RFC 5545)
const testoIcs = t => String(t).replace(/[\\;,]/g, c => "\\" + c).replace(/\r?\n/g, "\\n");
function piega(riga) {  // righe di al massimo 75 byte, continuate con uno spazio
  const enc = new TextEncoder(), pezzi = [];
  let pezzo = "", byte = 0;
  for (const c of riga) {
    const n = enc.encode(c).length;
    if (byte + n > (pezzi.length ? 74 : 75)) { pezzi.push(pezzo); pezzo = ""; byte = 0; }
    pezzo += c; byte += n;
  }
  return [...pezzi, pezzo].join("\r\n ");
}
// Identificativo stabile (materia, data, tipo): reimportando il file l'evento si aggiorna invece di duplicarsi.
// Il suffisso è quello del vecchio nome e non va cambiato, o gli eventi già importati si duplicherebbero.
function uidScadenza(s) {
  let h = 0x811c9dc5;
  for (const c of s.m.path) h = Math.imul(h ^ c.codePointAt(0), 0x01000193) >>> 0;
  return `${h.toString(16)}-${s.data}-${s.tipo}@portale-universita`;
}
function fileIcs(scadenze) {
  const adesso = new Date().toISOString().replace(/[-:]/g, "").replace(/\.\d+/, "");
  const righe = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Syllabird//IT", "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:Syllabird - scadenze"];
  scadenze.forEach(s => {
    const t = inizioFine(s), tipo = t.tuttoIlGiorno ? ";VALUE=DATE" : "";
    righe.push("BEGIN:VEVENT", "UID:" + uidScadenza(s), "DTSTAMP:" + adesso,
      `DTSTART${tipo}:${t.inizio}`, `DTEND${tipo}:${t.fine}`, "SUMMARY:" + testoIcs(titoloEvento(s)));
    if (s.note) righe.push("DESCRIPTION:" + testoIcs(s.note));
    PROMEMORIA[t.tuttoIlGiorno ? "tuttoIlGiorno" : "conOra"].forEach(quando =>
      righe.push("BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:" + testoIcs(titoloEvento(s)), "TRIGGER:" + quando, "END:VALARM"));
    righe.push("END:VEVENT");
  });
  righe.push("END:VCALENDAR");
  return righe.map(piega).join("\r\n") + "\r\n";
}

function esportaCalendario(path) {
  const m = path && trovaMateria(path), scadenze = scadenzeFuture(m ? [m] : materie);
  if (!scadenze.length) return toast("Nessuna scadenza in arrivo da esportare", true);
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([fileIcs(scadenze)], { type: "text/calendar;charset=utf-8" }));
  a.download = `scadenze ${m ? m.nome : "università"}.ics`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  toast(`${scadenze.length === 1 ? "1 scadenza esportata" : scadenze.length + " scadenze esportate"}: importa il file in Google Calendar (Impostazioni → Importa ed esporta) o aprilo dal telefono`);
}

$("#main").addEventListener("click", e => {
  const b = e.target.closest("[data-esporta-calendario]");
  if (b) esportaCalendario(b.dataset.esportaCalendario || null);
});
