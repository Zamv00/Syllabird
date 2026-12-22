// Repository GitHub agganciati alle materie. Le chiamate all'API partono dalla pagina, non dal server.
// Il token resta solo nel browser (localStorage).
const API_GITHUB = "https://api.github.com";
const DURATA_CACHE_GITHUB = 10 * 60 * 1000;  // senza token GitHub concede 60 richieste all'ora
const MAX_FILE_REPO = 2 * 1024 * 1024;
const TESTO_REPO = ["c", "h", "cpp", "hpp", "py", "java", "js", "ts", "md", "txt", "csv", "json", "sh", "html", "css", "xml", "yml", "yaml"];
const ICON_GITHUB = `<svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor"><path d="M8 0a8 8 0 0 0-2.53 15.59c.4.07.55-.17.55-.38v-1.33c-2.23.48-2.7-1.07-2.7-1.07-.36-.93-.89-1.17-.89-1.17-.73-.5.05-.49.05-.49.8.06 1.23.83 1.23.83.72 1.22 1.87.87 2.33.66.07-.52.28-.87.5-1.07-1.78-.2-3.65-.89-3.65-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82a7.6 7.6 0 0 1 4 0c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.66 3.95.29.25.54.73.54 1.48v2.2c0 .21.15.46.55.38A8 8 0 0 0 8 0z"/></svg>`;

const cacheGithub = new Map();  // richiesta -> { quando, risposta (promessa) }
const tokenGithub = () => localStorage.getItem("github-token") || "";
const percorsoApi = p => p.split("/").map(encodeURIComponent).join("/");
const linkGithub = u => /^https:\/\/github\.com\//.test(u || "") ? u : "https://github.com";

function github(percorso, grezzo = false) {
  const chiave = (grezzo ? "grezzo " : "") + percorso, c = cacheGithub.get(chiave);
  if (c && Date.now() - c.quando < DURATA_CACHE_GITHUB) return c.risposta;
  const risposta = chiamaGithub(percorso, grezzo);
  cacheGithub.set(chiave, { quando: Date.now(), risposta });
  risposta.catch(() => cacheGithub.delete(chiave));  // gli errori non restano in cache
  return risposta;
}

async function chiamaGithub(percorso, grezzo) {
  const headers = { Accept: grezzo ? "application/vnd.github.raw+json" : "application/vnd.github+json" };
  if (tokenGithub()) headers.Authorization = "Bearer " + tokenGithub();
  let r;
  try { r = await fetch(API_GITHUB + percorso, { headers }); }
  catch { throw new Error("GitHub non raggiungibile: controlla la connessione"); }
  if (r.ok) return grezzo ? r.text() : r.json();
  if ((r.status === 403 || r.status === 429) && r.headers.get("x-ratelimit-remaining") === "0") {
    const ora = new Date(+r.headers.get("x-ratelimit-reset") * 1000).toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit" });
    throw new Error(`Limite di richieste a GitHub raggiunto: riprova dopo le ${ora}${tokenGithub() ? "" : ", oppure aggiungi un token"}`);
  }
  if (r.status === 401) throw new Error("Token GitHub non valido o scaduto");
  if (r.status === 404) throw new Error(tokenGithub() ? "Non trovato: il repository non esiste o il token non può leggerlo"
    : "Non trovato: il repository non esiste, oppure è privato e serve un token");
  if (r.status === 409) throw new Error("Il repository è vuoto");
  throw new Error(`GitHub ha risposto con un errore (${r.status})`);
}

async function testoRepo(repo, percorso) {
  const testo = await github(`/repos/${repo}/contents/${percorsoApi(percorso)}`, true);
  return { testo: testo.replace(/\r\n/g, "\n"), codifica: "UTF-8", troncato: false };
}

// Riquadro di un repository nella pagina della materia; il contenuto arriva dopo, da riempiRepo()
const cartellaRepo = {};  // "materia|repo" -> cartella aperta nel repository
function bloccoRepo(m, repo, id = "") {
  return blocco({ chiave: "closed:repo:" + m.path + ":" + repo, icona: ICON_GITHUB, titolo: repo, classe: "repo",
    extra: `<span class="azioni-repo"><button class="btn" data-token-github data-stop title="Token per i repository privati">🔑</button>
      <a class="btn" href="https://github.com/${esc(repo)}" target="_blank" rel="noopener" data-stop>GitHub ↗</a></span>`,
    corpo: `<div class="vmsg">Caricamento…</div>`, attr: `${id ? ` id="${id}"` : ""} data-repo="${esc(repo)}" data-materia="${esc(m.path)}"` });
}

async function riempiRepo(sez) {
  const { repo, materia } = sez.dataset, cartella = cartellaRepo[materia + "|" + repo] || "";
  const corpo = sez.querySelector(".body");
  try {
    const [info, commit, voci] = await Promise.all([
      github(`/repos/${repo}`), github(`/repos/${repo}/commits?per_page=5`).catch(() => []),
      github(`/repos/${repo}/contents/${percorsoApi(cartella)}`)]);
    if (sez.isConnected) corpo.innerHTML = testaRepo(info) + elencoCommit(commit) + elencoFileRepo(repo, cartella, voci);
  } catch (e) {
    if (sez.isConnected) corpo.innerHTML = `<div class="repo-errore">${esc(e.message)}<span>
      <button class="btn" data-riprova-repo>Riprova</button><button class="btn" data-token-github>🔑 Token GitHub</button></span></div>`;
  }
}

function testaRepo(info) {
  const meta = [info.private ? "privato" : "pubblico", info.language, info.pushed_at && "aggiornato " + fmtDate(Date.parse(info.pushed_at) / 1000)];
  return `<div class="repo-testa"><p>${esc(info.description || "Nessuna descrizione")}</p><span class="meta">${esc(meta.filter(Boolean).join(" · "))}</span></div>`;
}

function elencoCommit(commit) {
  if (!Array.isArray(commit) || !commit.length) return "";
  return `<div class="sub">Ultimi commit</div>` + commit.map(c => {
    const autore = (c.commit.author && c.commit.author.name) || (c.author && c.author.login) || "";
    const data = c.commit.author && c.commit.author.date ? fmtDate(Date.parse(c.commit.author.date) / 1000) : "";
    return `<a class="repo-voce" href="${esc(linkGithub(c.html_url))}" target="_blank" rel="noopener" data-stop>
      <span class="nome">${esc(c.commit.message.split("\n")[0])}</span><span class="meta">${esc([autore, data].filter(Boolean).join(" · "))}</span></a>`;
  }).join("");
}

const leggibileRepo = v => v.type === "file" && v.size <= MAX_FILE_REPO && TESTO_REPO.includes((v.name.match(/\.([^.]+)$/) || [])[1]?.toLowerCase());
function elencoFileRepo(repo, cartella, voci) {
  const parti = cartella ? cartella.split("/") : [];
  const briciole = [`<button data-repo-cartella="">${esc(repo.split("/")[1])}</button>`,
    ...parti.map((p, i) => `<button data-repo-cartella="${esc(parti.slice(0, i + 1).join("/"))}">${esc(p)}</button>`)].join(" › ");
  const ordinate = (Array.isArray(voci) ? voci : []).sort((a, b) => (a.type !== "dir") - (b.type !== "dir") || a.name.localeCompare(b.name));
  return `<div class="sub repo-percorso">${briciole}</div>` + (ordinate.map(v => {
    if (v.type === "dir") return `<button class="repo-voce" data-repo-cartella="${esc(v.path)}"><span class="nome">📁 ${esc(v.name)}</span></button>`;
    const meta = `<span class="meta">${fmtSize(v.size || 0)}</span>`;
    if (leggibileRepo(v)) return `<button class="repo-voce" data-repo-file="${esc(v.path)}" data-url="${esc(linkGithub(v.html_url))}" data-size="${v.size}"><span class="nome">📄 ${esc(v.name)}</span>${meta}</button>`;
    return `<a class="repo-voce" href="${esc(linkGithub(v.html_url))}" target="_blank" rel="noopener" data-stop title="Apri su GitHub"><span class="nome">📄 ${esc(v.name)} ↗</span>${meta}</a>`;
  }).join("") || `<div class="vmsg">Cartella vuota</div>`);
}

// File del repository nel visualizzatore, in sola lettura
function apriFileRepo(repo, percorso, url, size) {
  const nome = percorso.split("/").pop(), ext = nome.split(".").pop().toLowerCase();
  apriViewer("github:" + repo + "/" + percorso, { file: { nome: nome.replace(/\.[^.]+$/, ""), ext, size: +size,
    tipo: ["md", "txt", "csv", "json"].includes(ext) ? "testo" : "codice", remoto: { repo, percorso, url } } });
}

document.addEventListener("click", e => {
  const sez = e.target.closest("section[data-repo]");
  if (e.target.closest("[data-token-github]")) return apriToken();
  if (!sez) return;
  const chiave = sez.dataset.materia + "|" + sez.dataset.repo;
  const cartella = e.target.closest("[data-repo-cartella]"), file = e.target.closest("[data-repo-file]");
  if (cartella) { cartellaRepo[chiave] = cartella.dataset.repoCartella; riempiRepo(sez); }
  else if (file) apriFileRepo(sez.dataset.repo, file.dataset.repoFile, file.dataset.url, file.dataset.size);
  else if (e.target.closest("[data-riprova-repo]")) riempiRepo(sez);
});

function apriToken() {
  const f = $("#token-form");
  f.token.value = tokenGithub();
  $("#token-rimuovi").hidden = !tokenGithub();
  chiudiMenu(); apriAiuto("token-sc");
  f.token.focus();
}
function salvaToken(token) {
  if (token) localStorage.setItem("github-token", token); else localStorage.removeItem("github-token");
  cacheGithub.clear();
  chiudiAiuto(false);
  toast(token ? "Token GitHub salvato in questo browser" : "Token GitHub rimosso");
  render();
}
$("#token-form").addEventListener("submit", e => { e.preventDefault(); salvaToken(e.target.token.value.trim()); });
$("#token-rimuovi").addEventListener("click", () => salvaToken(""));
