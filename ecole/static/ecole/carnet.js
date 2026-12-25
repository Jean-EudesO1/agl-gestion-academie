// Signale une note impossible et recalcule la moyenne pendant la saisie. Le serveur refait tous les contrôles.
(() => {
  const table = document.querySelector("[data-carnet]");
  if (!table) return;
  const lire = (texte) => (texte.trim() === "" ? null : Number(texte.trim().replace(",", ".")));
  const possible = (v) => v === null || (v >= 0 && v <= 20);

  table.addEventListener("input", ({ target }) => {
    const ligne = target.closest("tr");
    let somme = 0, total = 0;
    for (const champ of ligne.querySelectorAll("input")) {
      const v = lire(champ.value);
      champ.setAttribute("aria-invalid", !possible(v));
      if (v !== null && possible(v)) {
        somme += v * Number(champ.dataset.coef);
        total += Number(champ.dataset.coef);
      }
    }
    const case_ = ligne.querySelector("[data-moyenne]");
    const moyenne = total ? somme / total : null;
    case_.textContent = moyenne === null ? "–" : moyenne.toFixed(2).replace(".", ",");
    case_.className = moyenne === null ? "discret" : moyenne < 10 ? "rouge" : "vert";
  });

  // Entrée et flèches descendent ou montent dans la colonne, comme dans un tableur.
  table.addEventListener("keydown", (e) => {
    const pas = { Enter: 1, ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (!pas || !e.target.matches("input")) return;
    e.preventDefault();
    const cellule = e.target.closest("td");
    const ligne = cellule.parentElement;
    const voisine = pas > 0 ? ligne.nextElementSibling : ligne.previousElementSibling;
    const champ = voisine?.children[cellule.cellIndex]?.querySelector("input");
    champ?.focus();
    champ?.select();
  });
})();
