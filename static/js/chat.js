/**
 * chat.js — Temps réel WebSocket, points colorés de lecture (rouge/orange/vert),
 * frappe et recherche en temps réel dans les conversations et messages.
 */
(function () {
  "use strict";

  // ── 1. Recherche en temps réel dans les chats (filtrage instantané + API messages) ──
  var searchInput = document.querySelector("[data-rc-chat-search]");
  var convList = document.querySelector("[data-rc-conv-list]");
  var emptyFilterEl = document.querySelector("[data-rc-conv-empty]");
  var liveMsgBox = document.querySelector("[data-rc-live-search-results]");
  var liveMsgList = document.querySelector("[data-rc-live-search-list]");
  var searchDebounce = null;

  if (searchInput && convList) {
    searchInput.addEventListener("input", function () {
      var q = searchInput.value.trim().toLowerCase();
      var visibleCount = 0;
      convList.querySelectorAll("[data-rc-conv-item]").forEach(function (item) {
        var hay = item.getAttribute("data-rc-conv-haystack") || "";
        var match = !q || hay.indexOf(q) !== -1;
        item.style.display = match ? "" : "none";
        if (match) visibleCount += 1;
      });
      if (emptyFilterEl) {
        emptyFilterEl.classList.toggle("hidden", !q || visibleCount > 0);
      }

      window.clearTimeout(searchDebounce);
      if (!q || q.length < 2) {
        if (liveMsgBox) liveMsgBox.classList.add("hidden");
        return;
      }

      searchDebounce = window.setTimeout(function () {
        fetch("/api/chat/search/?q=" + encodeURIComponent(q), { credentials: "same-origin" })
          .then(function (r) { return r.ok ? r.json() : null; })
          .then(function (data) {
            if (!liveMsgBox || !liveMsgList || !data || !Array.isArray(data.results)) return;
            liveMsgList.innerHTML = "";
            if (!data.results.length) {
              liveMsgBox.classList.add("hidden");
              return;
            }
            data.results.slice(0, 6).forEach(function (msg) {
              var a = document.createElement("a");
              a.href = "/chat/?c=" + encodeURIComponent(msg.conversation_id);
              a.className = "block px-3 py-2 rounded-xl hover:bg-surface-alt transition";
              var who = document.createElement("p");
              who.className = "text-[11px] font-semibold text-primary truncate";
              who.textContent = msg.sender_name || "Message";
              var txt = document.createElement("p");
              txt.className = "text-xs text-text truncate";
              txt.textContent = msg.content || "Pièce jointe";
              a.appendChild(who);
              a.appendChild(txt);
              liveMsgList.appendChild(a);
            });
            liveMsgBox.classList.remove("hidden");
          })
          .catch(function () {});
      }, 250);
    });
  }

  // ── 2. Chat temps réel WebSocket + points colorés (rouge / orange / vert) ──
  var container = document.querySelector("[data-rc-chat-messages]");
  var form = document.querySelector("[data-rc-message-form]");
  var input = document.querySelector("[data-rc-message-input]");
  var typingBanner = document.querySelector("[data-rc-typing]");

  if (!container) return;

  var conversationId = container.getAttribute("data-conversation-id");
  var currentUserId = container.getAttribute("data-current-user-id");
  if (!conversationId || !window.RinoChat || !window.RinoChat.Socket) return;

  var knownIds = new Set();
  container.querySelectorAll("[data-message-id]").forEach(function (el) {
    knownIds.add(el.getAttribute("data-message-id"));
  });
  var lastMessageId = container.getAttribute("data-last-message-id") || "";
  var hasConnectedOnce = false;
  var typingTimeout = null;

  function scrollBottom() {
    container.scrollTop = container.scrollHeight;
  }
  scrollBottom();

  function escapeHtml(text) {
    var div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
  }

  function dotHtmlForStatus(status) {
    if (status === "failed") {
      return '<span class="rc-msg-dot rc-msg-dot--failed" title="Non envoyé"></span>';
    }
    if (status === "read") {
      return '<span class="rc-msg-dot rc-msg-dot--read" title="Lu"></span>';
    }
    return '<span class="rc-msg-dot rc-msg-dot--sent" title="Envoyé (non lu)"></span>';
  }

  function formatTime(iso) {
    if (!iso) return "";
    var d = new Date(iso);
    if (isNaN(d.getTime())) return "";
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  function appendMessage(msg) {
    if (!msg || !msg.id || knownIds.has(msg.id)) return;
    knownIds.add(msg.id);
    if (msg.status !== "failed") lastMessageId = msg.id;

    var isMine = msg.sender_id === currentUserId;
    var wrapper = document.createElement("div");
    wrapper.className = "flex " + (isMine ? "justify-end animate-slide-in-right" : "justify-start animate-fade-in-up");
    wrapper.setAttribute("data-message-id", msg.id);

    var bubbleClass = isMine
      ? "px-4 py-2.5 rounded-2xl rounded-tr-sm bg-bubble-out text-bubble-out-text shadow-sm"
      : "px-4 py-2.5 rounded-2xl rounded-tl-sm bg-bubble-in border border-border text-bubble-in-text shadow-sm";

    var bodyHtml = "";
    if (!isMine && msg.sender_name) {
      bodyHtml += '<p class="text-[11px] font-semibold text-primary mb-0.5">' + escapeHtml(msg.sender_name) + "</p>";
    }
    if (msg.content) {
      bodyHtml += '<p class="text-sm whitespace-pre-wrap break-words">' + escapeHtml(msg.content) + "</p>";
    }
    if (msg.attachment_url) {
      if (msg.attachment_mime && msg.attachment_mime.indexOf("image/") === 0) {
        bodyHtml += '<img src="' + escapeHtml(msg.attachment_url) + '" alt="Pièce jointe" class="mt-2 max-w-full rounded-xl max-h-60 object-cover">';
      } else {
        bodyHtml += '<a href="' + escapeHtml(msg.attachment_url) + '" target="_blank" rel="noopener" class="mt-2 inline-flex items-center gap-1 underline text-xs">' + escapeHtml(msg.attachment_name || "Fichier") + "</a>";
      }
    }

    var metaHtml = '<p class="text-[11px] text-text-secondary mt-1 ' + (isMine ? "text-right" : "") + '">' +
      escapeHtml(formatTime(msg.created_at)) +
      (isMine ? '<span data-msg-status-holder="' + escapeHtml(msg.id) + '">' + dotHtmlForStatus(msg.status) + "</span>" : "") +
      "</p>";

    wrapper.innerHTML = '<div class="max-w-xs lg:max-w-md"><div class="' + bubbleClass + '">' + bodyHtml + "</div>" + metaHtml + "</div>";
    container.appendChild(wrapper);
    scrollBottom();

    // Met à jour instantanément le dernier message + l'heure dans la liste des chats
    if (convList && msg.status !== "failed") {
      var convCard = convList.querySelector('[data-conv-id="' + conversationId + '"]');
      if (convCard) {
        var previewEl = convCard.querySelector("[data-conv-preview]");
        var timeEl = convCard.querySelector("[data-conv-time]");
        var previewText = (isMine ? "Vous : " : "") + (msg.content || ("📎 " + (msg.attachment_name || "Pièce jointe")));
        if (previewEl) previewEl.textContent = previewText;
        if (timeEl) timeEl.textContent = formatTime(msg.created_at);
        var prevHay = (convCard.getAttribute("data-rc-conv-haystack") || "").split(" ")[0] || "";
        convCard.setAttribute("data-rc-conv-haystack", (prevHay + " " + previewText).toLowerCase());
        convList.prepend(convCard);
      }
    }
  }

  function markDotsRead(messageIds) {
    if (!Array.isArray(messageIds)) return;
    messageIds.forEach(function (id) {
      var holder = container.querySelector('[data-msg-status-holder="' + id + '"]');
      if (holder) {
        holder.innerHTML = dotHtmlForStatus("read");
      }
    });
  }

  function resyncMissedMessages() {
    if (!lastMessageId) return;
    fetch("/api/chat/conversations/" + conversationId + "/messages/?after_id=" + encodeURIComponent(lastMessageId), {
      credentials: "same-origin",
    })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (data && Array.isArray(data.results)) {
          data.results.forEach(appendMessage);
        }
      })
      .catch(function () {});
  }

  var socket = new window.RinoChat.Socket(conversationId, {
    onOpen: function () {
      if (hasConnectedOnce) {
        resyncMissedMessages();
      }
      hasConnectedOnce = true;
      socket.sendEvent("message.read", {});
    },
    onEvent: function (evt) {
      if (evt.type === "message.new" && evt.payload) {
        appendMessage(evt.payload);
        if (evt.sender_id !== currentUserId) {
          socket.sendEvent("message.read", {});
        }
      } else if (evt.type === "inbox.update" && evt.payload) {
        var targetConvId = evt.payload.conversation_id;
        // Si le message concerne une AUTRE conversation, mettre à jour aperçu + badges non lus en direct
        if (targetConvId && targetConvId !== conversationId && convList) {
          var otherCard = convList.querySelector('[data-conv-id="' + targetConvId + '"]');
          if (otherCard) {
            var pEl = otherCard.querySelector("[data-conv-preview]");
            var tEl = otherCard.querySelector("[data-conv-time]");
            if (pEl) {
              pEl.textContent = evt.payload.content || ("📎 " + (evt.payload.attachment_name || "Pièce jointe"));
              pEl.classList.remove("text-text-secondary");
              pEl.classList.add("text-text", "font-semibold");
            }
            if (tEl) {
              tEl.textContent = formatTime(evt.payload.created_at);
              tEl.classList.remove("text-text-secondary");
              tEl.classList.add("text-primary", "font-semibold");
            }
            var badge = otherCard.querySelector("[data-conv-unread]");
            if (badge) {
              var nextVal = (parseInt(badge.textContent, 10) || 0) + 1;
              badge.textContent = nextVal > 99 ? "99+" : String(nextVal);
            } else if (pEl && pEl.parentNode) {
              var newBadge = document.createElement("span");
              newBadge.setAttribute("data-conv-unread", "");
              newBadge.className = "shrink-0 min-w-[20px] h-[20px] px-1.5 rounded-full bg-primary text-bubble-out-text text-[11px] font-bold flex items-center justify-center leading-none";
              newBadge.textContent = "1";
              pEl.parentNode.appendChild(newBadge);
            }
            convList.prepend(otherCard);
          }
          // Incrémente aussi le badge de l'icône Chats dans la sidebar
          var sidebarChats = document.querySelector('aside[data-rc-sidebar] a[aria-label="Chats"]');
          if (sidebarChats) {
            var sbBadge = sidebarChats.querySelector("[data-rc-unread-chats]");
            if (sbBadge) {
              var sbNext = (parseInt(sbBadge.textContent, 10) || 0) + 1;
              sbBadge.textContent = sbNext > 99 ? "99+" : String(sbNext);
            } else {
              var sbNew = document.createElement("span");
              sbNew.setAttribute("data-rc-unread-chats", "");
              sbNew.className = "absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-primary text-bubble-out-text text-[10px] font-bold flex items-center justify-center leading-none";
              sbNew.textContent = "1";
              sidebarChats.appendChild(sbNew);
            }
          }
        }
      } else if (evt.type === "message.read" && evt.payload && evt.payload.message_ids) {
        markDotsRead(evt.payload.message_ids);
      } else if (evt.type === "typing.start" && evt.sender_id !== currentUserId && typingBanner) {
        typingBanner.textContent = (evt.payload.display_name || "Quelqu'un") + " est en train d'écrire…";
        typingBanner.classList.remove("hidden");
      } else if (evt.type === "typing.stop" && typingBanner) {
        typingBanner.classList.add("hidden");
      } else if (evt.type === "error" && evt.payload) {
        if (window.RinoChat.toast) {
          window.RinoChat.toast(evt.payload.message || "Échec de l'envoi du message.", "error");
        }
      }
    },
  });

  if (input) {
    input.addEventListener("input", function () {
      socket.sendEvent("typing.start", {});
      window.clearTimeout(typingTimeout);
      typingTimeout = window.setTimeout(function () {
        socket.sendEvent("typing.stop", {});
      }, 1500);
    });
  }

  if (form && input) {
    form.addEventListener("submit", function (event) {
      var fileInput = form.querySelector('input[type="file"]');
      var hasFile = fileInput && fileInput.files && fileInput.files.length > 0;
      var text = input.value.trim();
      if (!hasFile && text) {
        event.preventDefault();
        var sent = socket.sendEvent("message.new", { content: text });
        if (sent) {
          input.value = "";
          socket.sendEvent("typing.stop", {});
        } else {
          // WebSocket hors ligne : affiche le message avec point rouge (non envoyé) + toast erreur
          appendMessage({
            id: "failed-" + Date.now(),
            sender_id: currentUserId,
            content: text,
            status: "failed",
            created_at: new Date().toISOString(),
          });
          input.value = "";
          if (window.RinoChat.toast) {
            window.RinoChat.toast("Connexion perdue : message non envoyé.", "error");
          }
        }
      }
    });
  }
})();
