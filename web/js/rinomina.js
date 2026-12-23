// Rinomina di un file, dalla sua riga o dal visualizzatore. L'estensione non si cambia.
let daRinominare = null;  // { path, forza }: forza dopo l'avviso sui link che smetteranno di funzionare

function apriRinomina(path) {
  const f = $("#rinomina-form"), nome = path.split("/").pop(), punto = nome.lastIndexOf(".");
  daRinominare = { path, forza: false };
  f.nome.value = nome.slice(0, punto);
  $("#rinomina-nota").textContent = `L'estensione resta ${nome.slice(punto)}`;
  $("#rinomina-invia").textContent = "Rinomina";
  erroreRinomina("");
  chiudiMenu(); apriAiuto("rinomina-sc");
  f.nome.focus(); f.nome.select();
}
function erroreRinomina(msg) { $("#rinomina-errore").textContent = msg; $("#rinomina-errore").hidden = !msg; }

// Quello che il browser ricorda di un file: aperti di recente e ripassi dell'AI ("ai:<scheda>:<percorso>")
function spostaRicordi(da, a) {
  localStorage.setItem("recenti", JSON.stringify(getRecenti().filter(p => p !== a).map(p => p === da ? a : p)));
  Object.keys(localStorage).filter(k => k.startsWith("ai:") && k.endsWith(":" + da)).forEach(k => {
    const voce = localStorage.getItem(k);
    localStorage.removeItem(k);  // prima, così lo spazio basta sempre
    localStorage.setItem(k.slice(0, -da.length) + a, voce);
  });
}

$("#rinomina-form").addEventListener("submit", async e => {
  e.preventDefault();
  const { path, forza } = daRinominare, nome = e.target.nome.value.trim();
  if (!nome) return erroreRinomina("Scrivi il nome del file");
  const aperto = appunto && appunto.path === path ? appunto : null;
  if (aperto && !await salvaAppunto()) return erroreRinomina("Le ultime modifiche non sono salvate: salvale prima di rinominare");
  $("#rinomina-invia").disabled = true;
  const d = await postJSON("/api/rinomina", { path, nome, forza });
  $("#rinomina-invia").disabled = false;
  if (d.collegato) { daRinominare.forza = true; $("#rinomina-invia").textContent = "Rinomina lo stesso"; }
  if (!d.ok) return erroreRinomina(d.errore);
  chiudiAiuto(false);
  if (d.path !== path) spostaRicordi(path, d.path);
  if (aperto) aperto.path = d.path;  // quello che si scrive nel frattempo si salva con il nome nuovo
  await ricarica();
  if (vFile && vFile.path === path) await apriViewer(d.path);
  toast(`Rinominato in "${d.path.split("/").pop()}"`);
});
