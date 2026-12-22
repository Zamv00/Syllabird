// Materia di esempio: si aggiunge dalla home vuota e si toglie tutta insieme.

const strisciaEsempio = () => albero.esempio ? `<div class="striscia-esempio"><span>${current === albero.esempio ? "Questa è una materia di esempio" : "Stai provando il portale con una materia di esempio"}: quando hai finito la puoi togliere.</span>
  <button class="btn" data-esempio="togli">Togli l'esempio</button></div>` : "";

document.addEventListener("click", async e => {
  const b = e.target.closest("[data-esempio]");
  if (!b) return;
  const azione = b.dataset.esempio;
  if (azione === "togli" && await chiedi({
    titolo: "Togliere la materia di esempio?",
    testo: "Si eliminano i suoi appunti, il programma, la preparazione e le scadenze. Le altre materie non cambiano.",
    pulsanti: [{ valore: "si", testo: `${ICON_CESTINO} Togli`, classe: "btn pericolo pieno" }],
  }) !== "si") return;
  b.disabled = true;
  const d = await postJSON("/api/esempio", { azione });
  b.disabled = false;
  if (!d.ok) return;
  if (azione === "togli") go("home");
  await ricarica();
  toast(azione === "togli" ? "Materia di esempio tolta" : "Materia di esempio aggiunta: aprila per provare il portale");
});
