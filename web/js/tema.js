// Tema applicato prima del primo disegno, così la pagina non lampeggia col tema sbagliato.
// Senza una scelta salvata ("chiaro" o "scuro") segue il sistema.
(function () {
  var scelta; try { scelta = localStorage.getItem("tema"); } catch (e) {}
  var scuro = scelta === "scuro" || (scelta !== "chiaro" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.tema = scuro ? "scuro" : "chiaro";
})();
