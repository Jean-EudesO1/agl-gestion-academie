document.querySelectorAll("[data-imprimer]").forEach((b) => {
  b.hidden = false;
  b.addEventListener("click", () => window.print());
});
document.querySelectorAll("select[data-envoi]").forEach((s) => s.addEventListener("change", () => s.form.submit()));
