// Novità del portale (versioni.json) e modifiche non ancora su GitHub.
let versioni = null;
const ISSUE_URL = "https://github.com/Zamv00/Syllabird/issues/";
function renderNovita() {
  const btn = $("#novita-btn");
  if (!versioni || !versioni.versione) { btn.hidden = true; return; }
  let vista = null; try { vista = localStorage.getItem("versioneVista"); } catch {}
  btn.hidden = false;
  btn.innerHTML = `<span>🆕</span><span>Novità</span><span class="v">v${esc(versioni.versione)}${versioni.beta ? `<span class="beta">beta</span>` : ""}</span>` +
    (vista !== versioni.versione ? `<i class="pallino" title="Nuova versione: leggi le novità"></i>` : "");
  const fmt = d => d ? new Date(d + "T12:00").toLocaleDateString("it-IT", { day: "numeric", month: "long", year: "numeric" }) : "";
  const voci = righe => `<ul>${righe.map(r => `<li>${esc(r.testo)}${r.issue ? `<a href="${ISSUE_URL}${r.issue}" target="_blank" rel="noopener" title="Apri la issue su GitHub">#${r.issue}</a>` : ""}</li>`).join("")}</ul>`;
  $("#novita-corpo").innerHTML = versioni.versioni.map((v, i) => `<section class="note-v">
    <h3>v${esc(v.versione)}${v.titolo ? ` · ${esc(v.titolo)}` : ""}${i === 0 && versioni.beta ? `<span class="beta">beta</span>` : ""}<small>${i === 0 ? "attuale · " : ""}${esc(fmt(v.data))}</small></h3>
    ${v.aggiunte.length ? `<h4>✨ Aggiunte</h4>${voci(v.aggiunte)}` : ""}
    ${v.correzioni.length ? `<h4>🔧 Correzioni</h4>${voci(v.correzioni)}` : ""}
  </section>`).join("") +
    (versioni.beta ? `<p class="nota">Le versioni 0.x sono beta: la 1.0 arriverà quando il portale sarà considerato completo.</p>` : "");
}
$("#novita-btn").addEventListener("click", () => {
  try { localStorage.setItem("versioneVista", versioni.versione); } catch {}
  renderNovita(); apriAiuto("novita-sc");
});

const ICON_NUVOLA = `<svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M7 19a5 5 0 0 1-.6-9.96A7 7 0 0 1 19.8 11 4 4 0 0 1 18 19z"/></svg>`;
let git = null;
async function aggiornaGit() {
  try { git = await fetch("/api/git").then(r => r.json()); } catch (e) { git = null; }
  const btn = $("#git-btn"), nf = git && git.disponibile ? git.file.length : 0, nc = git && git.disponibile ? git.commit.length : 0;
  btn.hidden = !(nf || nc);
  if (btn.hidden) return;
  btn.innerHTML = ICON_NUVOLA + `<span class="numero">${nf + nc}</span>`;
  btn.title = ["Da salvare su GitHub", nf && `${nf} file non ancora nel commit`, nc && `${nc} commit da inviare (push)`].filter(Boolean).join("\n");
  btn.setAttribute("aria-label", btn.title);
  const ETICHETTE = { nuovo: "Nuovo", modificato: "Modificato", eliminato: "Eliminato", rinominato: "Rinominato" };
  const nomeFile = path => { const i = path.lastIndexOf("/"); return `${esc(path.slice(i + 1))}${i > 0 ? ` <small>${esc(path.slice(0, i).replace(/\//g, " › "))}</small>` : ""}`; };
  $("#git-corpo").innerHTML =
    (nf ? `<h4>📄 File non ancora nel commit (${nf})</h4><ul class="git-lista">${git.file.map(f => `<li><span class="st ${f.stato}">${ETICHETTE[f.stato]}</span><span class="p">${nomeFile(f.path)}</span></li>`).join("")}</ul>` : "") +
    (nc ? `<h4>⬆️ Commit da inviare con push (${nc})</h4><ul class="git-lista">${git.commit.map(c => `<li><code>${esc(c.hash)}</code><span class="p">${esc(c.titolo)}</span></li>`).join("")}</ul>` : "") +
    `<p class="nota">Il portale mostra solo cosa manca: commit e push si fanno da terminale o da GitHub Desktop${git.ramo ? ` (ramo <b>${esc(git.ramo)}</b>)` : ""}.</p>`;
}
$("#git-btn").addEventListener("click", () => apriAiuto("git-sc"));
