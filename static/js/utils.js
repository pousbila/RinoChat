/**
 * utils.js — Utilitaires front RinoChat.
 *
 * Loader global : affiche le logo animé dès qu'un formulaire est soumis,
 * pour que l'utilisateur sache que son action est en cours (UX).
 * Opt-out : ajouter l'attribut data-no-loader sur un <form>.
 */
(function () {
  "use strict";

  var loader = document.querySelector("[data-rc-loader]");
  if (!loader) {
    return;
  }

  function showLoader() {
    loader.classList.add("is-active");
    loader.setAttribute("aria-hidden", "false");
    document.documentElement.setAttribute("aria-busy", "true");
  }

  function hideLoader() {
    loader.classList.remove("is-active");
    loader.setAttribute("aria-hidden", "true");
    document.documentElement.removeAttribute("aria-busy");
  }

  document.addEventListener("submit", function (event) {
    var form = event.target;
    if (!(form instanceof HTMLFormElement) || form.hasAttribute("data-no-loader")) {
      return;
    }
    // Laisse les autres handlers annuler la soumission avant d'afficher le loader.
    window.setTimeout(function () {
      if (event.defaultPrevented) {
        return;
      }
      showLoader();
      // Évite les doubles soumissions pendant le chargement.
      var buttons = form.querySelectorAll("button[type=submit], input[type=submit]");
      buttons.forEach(function (button) {
        button.setAttribute("aria-disabled", "true");
        button.style.pointerEvents = "none";
      });
    }, 0);
  });

  // Retour arrière du navigateur (bfcache) : ne jamais rester bloqué sur le loader.
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) {
      hideLoader();
    }
  });

  window.RinoChat = window.RinoChat || {};
  window.RinoChat.loader = { show: showLoader, hide: hideLoader };
})();
