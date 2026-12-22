// Backup: il server prepara uno zip con i dati, poi il browser lo scarica.

document.addEventListener("click", async e => {
  if (!e.target.closest("[data-backup]")) return;
  const ok = await chiedi({
    titolo: "Scaricare un backup?",
    testo: `Lo zip contiene materie, appunti, slide, codice e i dati del portale: programmi, preparazione, scadenze, libretto e cestino.
      La chiave di Gemini, il token di GitHub e i ripassi generati <b>non sono inclusi</b>: restano in questo browser.`,
    pulsanti: [{ valore: "si", testo: `${ICON_BACKUP} Scarica`, classe: "btn primario" }],
  });
  if (ok !== "si") return;
  toast("Preparo il backup…");
  const d = await postJSON("/api/backup", {});
  if (!d.ok) return;
  Object.assign(document.createElement("a"), { href: "/api/backup", download: "" }).click();
  if (d.saltati.length) await chiedi({ titolo: "Backup incompleto", annulla: "Ho capito",
    testo: `${d.saltati.length === 1 ? "Un file non si è potuto leggere" : d.saltati.length + " file non si sono potuti leggere"}, forse perché aperti in un altro programma: <b>${d.saltati.slice(0, 5).map(esc).join(", ")}${d.saltati.length > 5 ? "…" : ""}</b>. Chiudili e rifai il backup.`, pulsanti: [] });
  else toast(`Backup pronto: ${d.file} file, ${fmtSize(d.size)}`);
});
