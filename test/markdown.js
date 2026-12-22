// Prove del renderer Markdown, lanciate da test_markdown.py con: node markdown.js <cartella web/js>
const fs = require("fs"), vm = require("vm"), assert = require("assert");
const pagina = { document: { addEventListener() {}, querySelector: () => null }, localStorage: { getItem: () => null }, console };
vm.createContext(pagina);
for (const f of ["base.js", "markdown.js"]) vm.runInContext(fs.readFileSync(`${process.argv[2]}/${f}`, "utf8"), pagina, { filename: f });

vm.runInContext("var LINGUA = {}, colora = t => esc(t)", pagina);  // stanno in visualizzatore.js, che ha bisogno della pagina

// [caso, testo, pezzi che ci devono essere, pezzi che non ci devono essere]
const CASI = [
  ["codice e grassetto nei link", "[`x` **y**](https://a.it)", ["<code>x</code> <b>y</b></a>", 'href="https://a.it"']],
  ["elenco che parte da 3", "3. a\n4. b", ['<ol start="3">']],
  ["elenco che parte da 1", "1. a", ["<ol>"]],
  ["caselle nelle citazioni", "x\n\n> - [ ] a\n> - [ ] b\n\n- [ ] c", ['data-riga="2"', 'data-riga="3"', 'data-riga="5"']],
  ["citazione dentro citazione", "y\n> z\n> > - [ ] a", ['data-riga="2"']],
  ["link a un titolo", "# Teorema di Rolle\n[vai](#teorema-di-rolle)", ['data-titolo="teorema-di-rolle"', 'data-ancora="teorema-di-rolle"']],
  ["javascript: resta testo", "[a](javascript:alert(1))", ["javascript"], ["<a "]],
  ["HTML nel testo", "<img src=x onerror=1>", ["&lt;img"], ["<img"]],
  ["HTML in un link", "[<img src=x>](https://a.it)", ["&lt;img"], ["<img"]],
  ["HTML in un titolo", '# "><img src=x>', ["&gt;"], ["<img"]],
  ["virgolette in un'ancora", '[a](#"onclick="x)', ["data-ancora"], ['onclick="x']],
  ["virgolette in un indirizzo", '[a](https://a.it/"onclick="x)', ["<a "], ['"onclick="']],
  ["tabella", "| a | b |\n|---|---|\n| 1 | 2 |", ["<table", "<th", "2</td>"]],
  ["blocco di codice", "```\n<b> **x**\n```", ["&lt;b&gt; **x**"], ["<b>"]],
];
for (const [caso, testo, ci, non = []] of CASI) {
  pagina.testo = testo;
  const html = vm.runInContext("markdown(testo)", pagina);
  ci.forEach(p => assert(html.includes(p), `${caso}: manca ${p} in ${html}`));
  non.forEach(p => assert(!html.includes(p), `${caso}: non deve esserci ${p} in ${html}`));
}
pagina.testo = "Perché È Così ß İ";
assert.strictEqual(vm.runInContext("norm(testo).length", pagina), pagina.testo.length, "norm() non deve cambiare la lunghezza");
console.log(`${CASI.length + 1} prove del Markdown riuscite`);
