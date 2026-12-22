// Markdown in HTML per appunti e note. Tutto il testo è escapato; formule con KaTeX, codice con colora().
// Le caselle "- [ ]" hanno data-riga (numero della riga nel testo) per spuntarle dall'anteprima.

// KaTeX è la parte lenta dell'anteprima: ogni formula si calcola una volta sola
const formuleFatte = new Map();
function formula(tex, blocco) {
  if (!window.katex) return `<code>${esc(tex)}</code>`;
  const chiave = (blocco ? "B" : "I") + tex;
  if (!formuleFatte.has(chiave)) {
    if (formuleFatte.size > 2000) formuleFatte.clear();
    formuleFatte.set(chiave, katex.renderToString(tex, { displayMode: blocco, throwOnError: false, output: "html" }));
  }
  return formuleFatte.get(chiave);
}

// Immagine o link relativo all'appunto ("immagini/x.png", "../Slides/y.pdf"); url() dà l'indirizzo del file
const urlLocale = p => "/file?p=" + encodeURIComponent(p);
function fileRelativo(src, cartella, url = urlLocale) {
  const parti = cartella ? cartella.split("/") : [];
  let percorso = src;
  try { percorso = decodeURIComponent(src); } catch {}
  for (const x of percorso.split("/")) {
    if (x === "..") parti.pop(); else if (x && x !== ".") parti.push(x);
  }
  return url(parti.join("/"));
}

// "Teorema di Rolle" -> "teorema-di-rolle": lega i link interni (#teorema-di-rolle) ai titoli
const ancora = t => norm(t).replace(/[^\p{L}\p{N}\s-]/gu, "").trim().replace(/\s/g, "-");
document.addEventListener("click", e => {
  const a = e.target.closest("a[data-ancora]");
  if (!a) return;
  e.preventDefault();  // l'indirizzo della pagina indica la materia aperta: non va cambiato
  const titolo = [...a.closest(".md").querySelectorAll("[data-titolo]")].find(h => h.dataset.titolo === a.dataset.ancora);
  if (titolo) titolo.scrollIntoView({ block: "start" }); else toast("Titolo non trovato in questo appunto", true);
});

function mdInline(testo, cartella = "", url = urlLocale) {
  // Codice, formule, immagini e link diventano segnaposto, così il resto si può escapare e formattare
  const pezzi = [], metti = html => `\u0000${pezzi.push(html) - 1}\u0000`;
  const formatta = t => esc(t)
    .replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>")
    .replace(/(^|[^*\w])\*([^*\s][^*]*)\*/g, "$1<i>$2</i>")
    .replace(/(^|\W)_([^_\s][^_]*)_(?!\w)/g, "$1<i>$2</i>")
    .replace(/~~([^~]+)~~/g, "<s>$1</s>")
    .replace(/\u0000(\d+)\u0000/g, (_, i) => pezzi[i]);
  const link = (url, html) => metti(`<a href="${esc(url)}" target="_blank" rel="noopener">${html}</a>`);
  const interno = src => { try { return ancora(decodeURIComponent(src)); } catch { return ancora(src); } };
  // "\*", "\$"…: il carattere così com'è (anche nei Word convertiti in Markdown)
  const t = testo.replace(/\u0000/g, "")
    .replace(/`([^`]+)`/g, (_, c) => metti(`<code>${esc(c)}</code>`))
    .replace(/\\\$/g, () => metti("$"))
    .replace(/\$(?=\S)([^$\n]*?\S)\$(?!\d)/g, (_, f) => metti(formula(f, false)))
    .replace(/\\([\\`*_\[\]~|#>+\-.!()])/g, (_, c) => metti(esc(c)))
    .replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g, (_, alt, src) =>
      metti(`<img src="${esc(/^https?:/i.test(src) ? src : fileRelativo(src, cartella, url))}" alt="${esc(alt)}" loading="lazy">`))
    .replace(/\[([^\]]+)\]\(((?:https?:|mailto:)[^)\s]+)\)/gi, (_, txt, url) => link(url, formatta(txt)))
    .replace(/\[([^\]]+)\]\(#([^)\s]+)\)/g, (_, txt, src) => metti(`<a href="#" data-ancora="${esc(interno(src))}">${formatta(txt)}</a>`))
    .replace(/\[([^\]]+)\]\(([^)\s:]+)\)/g, (_, txt, src) => link(fileRelativo(src, cartella, url), formatta(txt)))
    .replace(/\bhttps?:\/\/[^\s<>"\u0000]+/g, u => link(u, esc(u)));
  return formatta(t);
}

const SEPARATORE_TABELLA = /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/;
const celle = riga => riga.trim().replace(/^\||(?<!\\)\|$/g, "").split(/(?<!\\)\|/).map(c => c.trim());  // "\|" resta nella cella

function tabella(righe, cartella, url) {
  const allinea = celle(righe[1]).map(c => c.endsWith(":") ? (c.startsWith(":") ? "center" : "right") : "");
  const riga = (r, tag) => "<tr>" + celle(r).map((c, i) => `<${tag}${allinea[i] ? ` style="text-align:${allinea[i]}"` : ""}>${mdInline(c, cartella, url)}</${tag}>`).join("") + "</tr>";
  return `<table><thead>${riga(righe[0], "th")}</thead><tbody>${righe.slice(2).map(r => riga(r, "td")).join("")}</tbody></table>`;
}

// cartella: dove sta il file, per immagini e link relativi; url: indirizzo di un file (di solito /file);
// livello: quanto abbassare i titoli (# diventa h1+livello); primaRiga: riga del testo intero da cui parte una citazione
function markdown(testo, { cartella = "", url = urlLocale, livello = 0, primaRiga = 0 } = {}) {
  const righe = testo.replace(/\r\n/g, "\n").split("\n"), out = [], liste = [];
  let par = [];
  const chiudiPar = () => { if (par.length) out.push(`<p>${par.map(r => mdInline(r, cartella, url)).join("<br>")}</p>`); par = []; };
  const chiudiLista = () => { const l = liste.pop(); out.push("</li>" + (l.tipo === "ol" ? "</ol>" : "</ul>")); };
  const chiudiTutto = () => { chiudiPar(); while (liste.length) chiudiLista(); };
  const voce = (tipo, rientro, inizio = 1) => {  // nuova voce di elenco; un rientro maggiore apre un elenco annidato
    chiudiPar();
    while (liste.length && (liste.at(-1).rientro > rientro || (liste.at(-1).rientro === rientro && liste.at(-1).tipo !== tipo))) chiudiLista();
    if (liste.length && liste.at(-1).rientro === rientro) out.push("</li>");
    else { out.push(tipo === "ol" ? `<ol${inizio === 1 ? "" : ` start="${inizio}"`}>` : `<ul${tipo === "check" ? ' class="md-check"' : ""}>`); liste.push({ tipo, rientro }); }
    out.push("<li>");
  };

  for (let i = 0; i < righe.length; i++) {
    const r = righe[i];
    let x;
    if ((x = r.match(/^\s*(```|~~~)\s*([\w+#-]*)/))) {
      chiudiTutto();
      let j = righe.findIndex((y, n) => n > i && y.trim().startsWith(x[1]));
      if (j < 0) j = righe.length;
      const lingua = x[2].toLowerCase();
      out.push(`<pre class="md-codice"><code>${colora(righe.slice(i + 1, j).join("\n"), LINGUA[lingua] || (lingua === "python" ? "py" : null))}</code></pre>`);
      i = j;
    } else if ((x = r.match(/^\s*\$\$(.*)$/))) {  // formula: $$ ... $$, anche su più righe
      chiudiTutto();
      const parti = [];
      let resto = x[1];
      while (!resto.includes("$$") && i + 1 < righe.length) { parti.push(resto); resto = righe[++i]; }
      parti.push(resto.split("$$")[0]);
      out.push(`<div class="md-formula">${formula(parti.join("\n"), true)}</div>`);
    } else if ((x = r.match(/^(#{1,6})\s+(.*?)\s*#*$/))) {
      chiudiTutto();
      const h = Math.min(6, x[1].length + livello);
      out.push(`<h${h} data-titolo="${esc(ancora(x[2]))}">${mdInline(x[2], cartella, url)}</h${h}>`);
    } else if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(r)) {
      chiudiTutto(); out.push("<hr>");
    } else if (/^\s*>/.test(r)) {
      chiudiTutto();
      const citate = [], inizio = primaRiga + i;
      while (i < righe.length && /^\s*>/.test(righe[i])) citate.push(righe[i++].replace(/^\s*>\s?/, ""));
      i--;
      out.push(`<blockquote>${markdown(citate.join("\n"), { cartella, url, livello, primaRiga: inizio })}</blockquote>`);
    } else if (r.includes("|") && SEPARATORE_TABELLA.test(righe[i + 1] || "")) {
      chiudiTutto();
      const t = [];
      while (i < righe.length && righe[i].includes("|")) t.push(righe[i++]);
      i--;
      out.push(tabella(t, cartella, url));
    } else if ((x = r.match(/^(\s*)[-*+]\s+\[( |x|X)\]\s?(.*)$/))) {
      voce("check", x[1].length);
      out.push(`<label><input type="checkbox" data-riga="${primaRiga + i}"${x[2] !== " " ? " checked" : ""}><span>${mdInline(x[3], cartella, url)}</span></label>`);
    } else if ((x = r.match(/^(\s*)[-*+]\s+(.*)$/))) {
      voce("ul", x[1].length); out.push(mdInline(x[2], cartella, url));
    } else if ((x = r.match(/^(\s*)(\d{1,9})[.)]\s+(.*)$/))) {
      voce("ol", x[1].length, +x[2]); out.push(mdInline(x[3], cartella, url));
    } else if (!r.trim()) {
      chiudiPar();
    } else if (liste.length && /^\s/.test(r)) {  // testo rientrato: continua la voce
      out.push("<br>" + mdInline(r.trim(), cartella, url));
    } else {
      while (liste.length) chiudiLista();
      par.push(r);
    }
  }
  chiudiTutto();
  return out.join("");
}
