// Barra delle sezioni nella pagina di una materia: resta in alto, porta alla sezione e segue lo scorrimento.

// voci: [{ id, nome, conta? }]; id "" è la cima della pagina (Panoramica)
function barraSezioni(voci) {
  return `<nav class="sezioni" aria-label="Sezioni della materia"><div class="sezioni-voci">${voci.map(v =>
    `<button data-sezione="${esc(v.id)}">${esc(v.nome)}${v.conta != null ? `<small>${v.conta}</small>` : ""}</button>`).join("")}</div></nav>`;
}

// Voce scelta con un clic: resta evidenziata finché non si scorre a mano (anche se la pagina finisce prima)
let sezioneScelta = null;
["wheel", "touchstart", "keydown"].forEach(t => addEventListener(t, () => { sezioneScelta = null; }, { passive: true }));

function vaiASezione(id) {
  sezioneScelta = id;
  aggiornaSezioneAttiva();
  const comportamento = riduciMovimento.matches ? "auto" : "smooth";
  const s = id && document.getElementById(id);
  if (!s) return $("#pagina").scrollTo({ top: 0, behavior: comportamento });
  if (s.classList.contains("closed")) {  // come un clic sull'intestazione: si apre e lo stato si ricorda
    s.classList.remove("closed");
    localStorage.setItem(s.dataset.key, "0");
  }
  s.scrollIntoView({ behavior: comportamento, block: "start" });
}

// Voce attiva: l'ultima sezione il cui inizio è già sotto la barra
function aggiornaSezioneAttiva() {
  const barra = $("#main .sezioni");
  if (!barra) return;
  const limite = barra.getBoundingClientRect().bottom + 12, voci = [...barra.querySelectorAll("[data-sezione]")];
  const scelta = sezioneScelta !== null && voci.find(v => v.dataset.sezione === sezioneScelta);
  if (scelta) return voci.forEach(v => v.classList.toggle("attiva", v === scelta));
  let attiva = voci[0];
  for (const v of voci.slice(1)) {
    const s = document.getElementById(v.dataset.sezione);
    if (s && s.getBoundingClientRect().top <= limite) attiva = v;
  }
  const p = $("#pagina");
  if (p.scrollTop + p.clientHeight >= p.scrollHeight - 4) attiva = voci[voci.length - 1];  // in fondo: l'ultima, anche se corta
  voci.forEach(v => v.classList.toggle("attiva", v === attiva));
}

$("#main").addEventListener("click", e => {
  const v = e.target.closest("[data-sezione]");
  if (v) vaiASezione(v.dataset.sezione);
});
let sezioneTimer = 0;
$("#pagina").addEventListener("scroll", () => {
  if (!sezioneTimer) sezioneTimer = requestAnimationFrame(() => { sezioneTimer = 0; aggiornaSezioneAttiva(); });
}, { passive: true });
