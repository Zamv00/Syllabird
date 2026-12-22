// Cestino degli appunti Markdown: elenco, ripristino ed eliminazione definitiva.

async function apriCestino() {
  const d = await fetch("/api/cestino").then(r => r.json()).catch(() => ({ errore: "il portale non risponde" }));
  if (d.errore) return toast(d.errore, true);
  const nome = p => prettify(p.split("/").pop().replace(/\.md$/i, ""));
  const dove = p => { const m = materiaOf(p), c = p.split("/").slice(2, -1); if (m) c[0] = m.nome; return c.join(" › "); };
  const quando = s => { const t = new Date(s); return isNaN(t) ? "" : "eliminato il " + t.toLocaleString("it-IT", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }); };
  $("#cestino-corpo").innerHTML = d.appunti.length ? `<ul class="cestino-voci">${d.appunti.map(a => `<li data-id="${esc(a.id)}" data-nome="${esc(nome(a.path))}">
      <span class="testo"><b>${esc(nome(a.path))}</b><small>${esc([dove(a.path), quando(a.data), fmtSize(a.size)].filter(Boolean).join(" · "))}</small></span>
      <button class="btn" data-cestino-azione="ripristina">Ripristina</button><button class="btn pericolo" data-cestino-azione="elimina">Elimina per sempre</button></li>`).join("")}</ul>
    ${d.appunti.length > 1 ? `<div class="pr-azioni"><button class="btn pericolo" data-cestino-azione="svuota">${ICON_CESTINO} Svuota il cestino</button></div>` : ""}`
    : `<div class="empty">Il cestino è vuoto</div>`;
  chiudiMenu(); apriAiuto("cestino-sc");
}

async function ripristina(id) {
  const d = await postJSON("/api/cestino", { azione: "ripristina", id });
  if (!d.ok) return false;
  await ricarica();
  toast(`Ripristinato: ${prettify(d.path.split("/").pop())}`, false, { testo: "Apri", fai: () => apriViewer(d.path) });
  return true;
}

$("#cestino-corpo").addEventListener("click", async e => {
  const b = e.target.closest("[data-cestino-azione]");
  if (!b) return;
  const azione = b.dataset.cestinoAzione, riga = b.closest("li"), id = riga && riga.dataset.id;
  if (azione === "ripristina") { if (await ripristina(id)) chiudiAiuto(false); return; }
  const ok = await chiedi({
    titolo: azione === "svuota" ? "Svuotare il cestino?" : `Eliminare per sempre "${riga.dataset.nome}"?`,
    testo: azione === "svuota" ? "Tutti gli appunti nel cestino vengono cancellati. <b>Non si può annullare.</b>" : "<b>Non si può annullare.</b>",
    pulsanti: [{ valore: "si", testo: `${ICON_CESTINO} ${azione === "svuota" ? "Svuota" : "Elimina per sempre"}`, classe: "btn pericolo pieno" }],
  });
  if (ok === "si" && (await postJSON("/api/cestino", { azione, id })).ok) await ricarica();
  apriCestino();
});
document.addEventListener("click", e => { if (e.target.closest("[data-cestino]")) apriCestino(); });
