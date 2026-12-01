/**
 * utils.js — Utilitaires front RinoChat.
 *
 * 1. Loader global : affiche le logo animé dès qu'un formulaire est soumis.
 *    Opt-out : ajouter l'attribut data-no-loader sur un <form>.
 * 2. Toasts en bas à droite : auto-fermeture (4,5 s) + API window.RinoChat.toast().
 */
(function () {
  "use strict";

  // ── 1. Loader global ──
  var loader = document.querySelector("[data-rc-loader]");

  function showLoader() {
    if (!loader) return;
    loader.classList.add("is-active");
    loader.setAttribute("aria-hidden", "false");
    document.documentElement.setAttribute("aria-busy", "true");
  }

  function hideLoader() {
    if (!loader) return;
    loader.classList.remove("is-active");
    loader.setAttribute("aria-hidden", "true");
    document.documentElement.removeAttribute("aria-busy");
  }

  if (loader) {
    document.addEventListener("submit", function (event) {
      var form = event.target;
      if (
        !(form instanceof HTMLFormElement) ||
        form.hasAttribute("data-no-loader") ||
        (form.getAttribute("method") || "").toLowerCase() === "dialog"
      ) {
        return;
      }
      window.setTimeout(function () {
        if (event.defaultPrevented) {
          return;
        }
        showLoader();
        var buttons = form.querySelectorAll("button[type=submit], input[type=submit]");
        buttons.forEach(function (button) {
          button.setAttribute("aria-disabled", "true");
          button.style.pointerEvents = "none";
        });
      }, 0);
    });

    window.addEventListener("pageshow", function (event) {
      if (event.persisted) {
        hideLoader();
      }
    });
  }

  // ── 2. Notifications Toast (bas-droite) ──
  function dismissToast(el) {
    if (!el || el.dataset.dismissed) return;
    el.dataset.dismissed = "1";
    el.classList.add("is-leaving");
    window.setTimeout(function () {
      if (el.parentNode) el.parentNode.removeChild(el);
    }, 260);
  }

  function bindToast(el) {
    var closeBtn = el.querySelector("[data-rc-toast-close]");
    if (closeBtn) {
      closeBtn.addEventListener("click", function () { dismissToast(el); });
    }
    window.setTimeout(function () { dismissToast(el); }, 4500);
  }

  document.querySelectorAll("[data-rc-toast]").forEach(bindToast);

  function showToast(message, level) {
    var container = document.getElementById("rc-toast-container");
    if (!container) return;
    var borderClass = level === "error" ? "border-danger/50" : level === "success" ? "border-success/50" : level === "warning" ? "border-warning/50" : "border-primary/50";
    var dotClass = level === "error" ? "bg-danger" : level === "success" ? "bg-success" : level === "warning" ? "bg-warning" : "bg-primary";

    var toast = document.createElement("div");
    toast.className = "rc-toast pointer-events-auto flex items-start gap-3 px-4 py-3 rounded-2xl shadow-xl border bg-surface text-text " + borderClass;
    toast.setAttribute("role", "alert");

    var dot = document.createElement("span");
    dot.className = "mt-0.5 shrink-0 w-2.5 h-2.5 rounded-full " + dotClass;

    var text = document.createElement("span");
    text.className = "text-sm font-medium flex-1 leading-snug";
    text.textContent = message;

    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "text-text-secondary hover:text-text text-xs leading-none p-1";
    btn.setAttribute("data-rc-toast-close", "");
    btn.setAttribute("aria-label", "Fermer");
    btn.textContent = "✕";

    toast.appendChild(dot);
    toast.appendChild(text);
    toast.appendChild(btn);
    container.appendChild(toast);
    bindToast(toast);
  }

  window.RinoChat = window.RinoChat || {};
  window.RinoChat.loader = { show: showLoader, hide: hideLoader };
  window.RinoChat.toast = showToast;
})();
