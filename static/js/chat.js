/**
 * chat.js — Temps réel WebSocket V2.0 :
 *  - Recherche live dans les conversations + messages
 *  - Points colorés de lecture (rouge / orange / vert)
 *  - Frappe multi-utilisateurs (max 3 noms)
 *  - Brouillons synchronisés (PATCH /api/chat/conversations/<id>/draft/)
 *  - Prévisualisation média avant envoi
 *  - Titre d'onglet dynamique "(N) RinoChat" + son discret Web Audio API
 *  - Raccourcis clavier (Ctrl+K, Échap)
 */
(function () {
  "use strict";

  function getCookie(name) {
    var m = document.cookie.match("(^|;)\\s*" + name + "\\s*=\\s*([^;]+)");
    return m ? decodeURIComponent(m.pop()) : "";
  }

  // ── 1. Recherche live & Raccourci Ctrl+K ──
  var searchInput = document.querySelector("[data-rc-chat-search]");
  var convList = document.querySelector("[data-rc-conv-list]");
  var emptyFilterEl = document.querySelector("[data-rc-conv-empty]");
  var liveMsgBox = document.querySelector("[data-rc-live-search-results]");
  var liveMsgList = document.querySelector("[data-rc-live-search-list]");
  var searchDebounce = null;

  document.addEventListener("keydown", function (e) {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k" && searchInput) {
      e.preventDefault();
      searchInput.focus();
      searchInput.select();
    } else if (e.key === "Escape" && searchInput && document.activeElement === searchInput) {
      searchInput.value = "";
      searchInput.dispatchEvent(new Event("input"));
      searchInput.blur();
    }
  });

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

  // ── 2. Prévisualisation média avant envoi ──
  var fileInput = document.querySelector("[data-rc-file-input]");
  var previewBox = document.querySelector("[data-rc-media-preview]");
  var previewImg = document.querySelector("[data-rc-preview-img]");
  var previewName = document.querySelector("[data-rc-preview-name]");
  var previewSize = document.querySelector("[data-rc-preview-size]");
  var previewClear = document.querySelector("[data-rc-preview-clear]");

  function clearMediaPreview() {
    if (fileInput) fileInput.value = "";
    if (previewBox) {
      previewBox.classList.add("hidden");
      previewBox.classList.remove("flex");
    }
    if (previewImg) {
      previewImg.src = "";
      previewImg.classList.add("hidden");
    }
  }

  if (fileInput && previewBox) {
    fileInput.addEventListener("change", function () {
      var file = fileInput.files && fileInput.files[0];
      if (!file) { clearMediaPreview(); return; }
      previewBox.classList.remove("hidden");
      previewBox.classList.add("flex");
      if (previewName) previewName.textContent = file.name;
      if (previewSize) {
        var kb = Math.round(file.size / 1024);
        previewSize.textContent = kb >= 1024 ? (kb / 1024).toFixed(1) + " Mo" : kb + " Ko";
      }
      if (previewImg && file.type && file.type.indexOf("image/") === 0) {
        var reader = new FileReader();
        reader.onload = function (ev) {
          previewImg.src = ev.target.result;
          previewImg.classList.remove("hidden");
        };
        reader.readAsDataURL(file);
      } else if (previewImg) {
        previewImg.classList.add("hidden");
      }
    });
    if (previewClear) previewClear.addEventListener("click", clearMediaPreview);
  }

  // ── 3. Chat temps réel WebSocket, titre dynamique, son, frappe multi-utilisateurs, brouillons ──
  var container = document.querySelector("[data-rc-chat-messages]");
  var form = document.querySelector("[data-rc-message-form]");
  var input = document.querySelector("[data-rc-message-input]");
  var typingBanner = document.querySelector("[data-rc-typing]");

  if (!container) return;

  var conversationId = container.getAttribute("data-conversation-id");
  var currentUserId = container.getAttribute("data-current-user-id");
  var notifySoundEnabled = container.getAttribute("data-notify-sound") === "1";
  var enterToSend = container.getAttribute("data-enter-to-send") !== "0";
  var baseDocTitle = document.title.replace(/^\(\d+\+?\)\s*/, "");
  var unreadTotal = parseInt(container.getAttribute("data-initial-unread") || "0", 10) || 0;

  function updateTabTitle(count) {
    unreadTotal = Math.max(0, count);
    document.title = unreadTotal > 0 ? "(" + (unreadTotal > 99 ? "99+" : unreadTotal) + ") " + baseDocTitle : baseDocTitle;
  }
  updateTabTitle(unreadTotal);

  function playNotificationBeep() {
    if (!notifySoundEnabled) return;
    try {
      var AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      var ctx = new AudioCtx();
      var osc = ctx.createOscillator();
      var gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(720, ctx.currentTime);
      gain.gain.setValueAtTime(0.06, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.16);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.16);
    } catch (e) {}
  }

  if (!conversationId || !window.RinoChat || !window.RinoChat.Socket) return;

  var knownIds = new Set();
  container.querySelectorAll("[data-message-id]").forEach(function (el) {
    knownIds.add(el.getAttribute("data-message-id"));
  });
  var lastMessageId = container.getAttribute("data-last-message-id") || "";
  var hasConnectedOnce = false;
  var typingTimeout = null;
  var draftTimeout = null;
  var typingUsers = new Map();

  function renderTypingBanner() {
    if (!typingBanner) return;
    var names = Array.from(typingUsers.values());
    if (!names.length) {
      typingBanner.classList.add("hidden");
      return;
    }
    var text = "";
    if (names.length === 1) {
      text = names[0] + " est en train d'écrire…";
    } else if (names.length <= 3) {
      text = names.slice(0, -1).join(", ") + " et " + names[names.length - 1] + " écrivent…";
    } else {
      text = names.slice(0, 3).join(", ") + " et " + (names.length - 3) + " autre(s) écrivent…";
    }
    typingBanner.textContent = text;
    typingBanner.classList.remove("hidden");
  }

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
      if (holder) holder.innerHTML = dotHtmlForStatus("read");
    });
  }

  function saveDraftRemote(text) {
    fetch("/api/chat/conversations/" + conversationId + "/draft/", {
      method: "PATCH",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": getCookie("csrftoken"),
      },
      body: JSON.stringify({ draft_text: text }),
    }).catch(function () {});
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
      if (hasConnectedOnce) resyncMissedMessages();
      hasConnectedOnce = true;
      socket.sendEvent("message.read", {});
    },
    onEvent: function (evt) {
      if (evt.type === "message.new" && evt.payload) {
        appendMessage(evt.payload);
        if (evt.sender_id !== currentUserId) {
          playNotificationBeep();
          socket.sendEvent("message.read", {});
        }
      } else if (evt.type === "inbox.update" && evt.payload) {
        var targetConvId = evt.payload.conversation_id;
        if (targetConvId && targetConvId !== conversationId) {
          playNotificationBeep();
          updateTabTitle(unreadTotal + 1);
          if (convList) {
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
          }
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
      } else if (evt.type === "message.reaction" && evt.payload) {
        var rBox = container.querySelector('[data-msg-reactions="' + evt.payload.message_id + '"]');
        if (rBox && Array.isArray(evt.payload.reactions)) {
          rBox.innerHTML = evt.payload.reactions.map(function (r) {
            return '<span class="px-1.5 py-0.5 rounded-full bg-surface border border-border text-[11px]">' + escapeHtml(r.emoji) + " " + r.count + "</span>";
          }).join("");
        }
      } else if (evt.type === "message.edited" && evt.payload) {
        var editedNode = container.querySelector('[data-message-id="' + evt.payload.message_id + '"] [data-msg-text]');
        if (editedNode) editedNode.textContent = evt.payload.content || "";
      } else if (evt.type === "message.deleted" && evt.payload) {
        var delNode = container.querySelector('[data-message-id="' + evt.payload.message_id + '"] [data-msg-text]');
        if (delNode) delNode.innerHTML = '<span class="italic opacity-75">Message supprimé</span>';
      } else if (evt.type === "typing.start" && evt.sender_id && evt.sender_id !== currentUserId) {
        typingUsers.set(evt.sender_id, (evt.payload && evt.payload.display_name) || "Quelqu'un");
        renderTypingBanner();
      } else if (evt.type === "typing.stop" && evt.sender_id) {
        typingUsers.delete(evt.sender_id);
        renderTypingBanner();
      } else if (evt.type === "error" && evt.payload) {
        if (window.RinoChat.toast) {
          window.RinoChat.toast(evt.payload.message || "Échec de l'envoi du message.", "error");
        }
      }
    },
  });

  // ── 4. Interactions V2.1 (réactions, réponse, édition, suppression, favoris, vue unique, vocaux) ──
  var replyBanner = document.querySelector("[data-rc-reply-banner]");
  var replyAuthor = document.querySelector("[data-rc-reply-banner-author]");
  var replyText = document.querySelector("[data-rc-reply-banner-text]");
  var replyInput = document.querySelector("[data-rc-reply-input]");
  var replyClear = document.querySelector("[data-rc-reply-clear]");

  function clearReply() {
    if (replyInput) replyInput.value = "";
    if (replyBanner) { replyBanner.classList.add("hidden"); replyBanner.classList.remove("flex"); }
  }
  if (replyClear) replyClear.addEventListener("click", clearReply);

  container.addEventListener("click", function (ev) {
    var reactBtn = ev.target.closest("[data-rc-react]");
    if (reactBtn) {
      fetch("/api/chat/messages/" + reactBtn.getAttribute("data-rc-react") + "/react/", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": getCookie("csrftoken") },
        body: JSON.stringify({ emoji: reactBtn.getAttribute("data-emoji") }),
      }).catch(function () {});
      return;
    }
    var repBtn = ev.target.closest("[data-rc-reply]");
    if (repBtn && replyInput && replyBanner) {
      replyInput.value = repBtn.getAttribute("data-rc-reply");
      if (replyAuthor) replyAuthor.textContent = "Réponse à " + (repBtn.getAttribute("data-reply-author") || "");
      if (replyText) replyText.textContent = repBtn.getAttribute("data-reply-snippet") || "";
      replyBanner.classList.remove("hidden");
      replyBanner.classList.add("flex");
      if (input) input.focus();
      return;
    }
    var starBtn = ev.target.closest("[data-rc-star]");
    if (starBtn) {
      fetch("/api/chat/messages/" + starBtn.getAttribute("data-rc-star") + "/star/", {
        method: "POST",
        credentials: "same-origin",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
      }).then(function (r) { return r.json(); }).then(function (d) {
        if (window.RinoChat.toast) window.RinoChat.toast(d.starred ? "Ajouté aux favoris ⭐" : "Retiré des favoris", "info");
      }).catch(function () {});
      return;
    }
    var editBtn = ev.target.closest("[data-rc-edit]");
    if (editBtn) {
      var mid = editBtn.getAttribute("data-rc-edit");
      var curEl = container.querySelector('[data-message-id="' + mid + '"] [data-msg-text]');
      var nextTxt = window.prompt("Modifier le message (fenêtre 15 min) :", curEl ? curEl.textContent.trim() : "");
      if (nextTxt && nextTxt.trim()) {
        fetch("/api/chat/messages/" + mid + "/", {
          method: "PATCH",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json", "X-CSRFToken": getCookie("csrftoken") },
          body: JSON.stringify({ content: nextTxt.trim() }),
        }).catch(function () {});
      }
      return;
    }
    var delBtn = ev.target.closest("[data-rc-delete]");
    if (delBtn) {
      var delId = delBtn.getAttribute("data-rc-delete");
      var scope = delBtn.getAttribute("data-scope") || "me";
      fetch("/api/chat/messages/" + delId + "/?scope=" + encodeURIComponent(scope), {
        method: "DELETE",
        credentials: "same-origin",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
      }).then(function (r) {
        if (r.ok && scope === "me") {
          var row = container.querySelector('[data-message-id="' + delId + '"]');
          if (row) row.remove();
        }
      }).catch(function () {});
      return;
    }
    var voBtn = ev.target.closest("[data-rc-view-once]");
    if (voBtn) {
      fetch("/api/chat/messages/" + voBtn.getAttribute("data-rc-view-once") + "/view-once/", {
        method: "POST",
        credentials: "same-origin",
        headers: { "X-CSRFToken": getCookie("csrftoken") },
      }).then(function (r) { return r.json(); }).then(function (d) {
        if (d.attachment_url) {
          window.open(d.attachment_url, "_blank", "noopener");
          voBtn.textContent = "👁️ Média vue unique ouvert";
        } else if (window.RinoChat.toast) {
          window.RinoChat.toast("Ce média vue unique a déjà été consulté.", "error");
        }
      }).catch(function () {});
      return;
    }
    var spdBtn = ev.target.closest("[data-rc-audio-speed]");
    if (spdBtn) {
      var aud = spdBtn.parentNode && spdBtn.parentNode.querySelector("[data-rc-audio]");
      if (aud) {
        var speeds = [1, 1.5, 2];
        var nextSpd = speeds[(speeds.indexOf(aud.playbackRate) + 1) % speeds.length];
        aud.playbackRate = nextSpd;
        spdBtn.textContent = nextSpd + "x";
      }
    }
  });

  // Enregistrement vocal in-app (MediaRecorder)
  var voiceBtn = document.querySelector("[data-rc-voice-btn]");
  var mediaRecorder = null;
  var voiceChunks = [];
  if (voiceBtn && navigator.mediaDevices && window.MediaRecorder) {
    voiceBtn.addEventListener("click", function () {
      if (mediaRecorder && mediaRecorder.state === "recording") {
        mediaRecorder.stop();
        voiceBtn.textContent = "🎙️";
        return;
      }
      navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
        voiceChunks = [];
        mediaRecorder = new MediaRecorder(stream);
        var startedAt = Date.now();
        mediaRecorder.ondataavailable = function (e) { if (e.data.size > 0) voiceChunks.push(e.data); };
        mediaRecorder.onstop = function () {
          stream.getTracks().forEach(function (t) { t.stop(); });
          var blob = new Blob(voiceChunks, { type: "audio/webm" });
          var fd = new FormData();
          fd.append("attachment", blob, "voice.webm");
          fd.append("is_voice", "1");
          fd.append("voice_duration_seconds", String(Math.max(1, Math.round((Date.now() - startedAt) / 1000))));
          fetch("/api/chat/conversations/" + conversationId + "/messages/", {
            method: "POST",
            credentials: "same-origin",
            headers: { "X-CSRFToken": getCookie("csrftoken") },
            body: fd,
          }).then(function (r) { if (r.ok) window.location.reload(); }).catch(function () {});
        };
        mediaRecorder.start();
        voiceBtn.textContent = "⏹️";
      }).catch(function () {
        if (window.RinoChat.toast) window.RinoChat.toast("Accès au microphone refusé.", "error");
      });
    });
  }

  if (input) {
    input.addEventListener("keydown", function (e) {
      if (e.key === "ArrowUp" && !input.value.trim()) {
        var myMsgs = container.querySelectorAll('[data-sender-id="' + currentUserId + '"] [data-rc-edit]');
        if (myMsgs.length) {
          e.preventDefault();
          myMsgs[myMsgs.length - 1].click();
        }
        return;
      }
      if (e.key === "Enter" && !enterToSend) {
        if (e.ctrlKey || e.metaKey) {
          e.preventDefault();
          if (form) form.requestSubmit();
        } else {
          e.preventDefault();
        }
      }
    });

    input.addEventListener("input", function () {
      socket.sendEvent("typing.start", {});
      window.clearTimeout(typingTimeout);
      typingTimeout = window.setTimeout(function () {
        socket.sendEvent("typing.stop", {});
      }, 1500);

      window.clearTimeout(draftTimeout);
      draftTimeout = window.setTimeout(function () {
        saveDraftRemote(input.value);
      }, 600);
    });
  }

  if (form && input) {
    form.addEventListener("submit", function (event) {
      var hasFile = fileInput && fileInput.files && fileInput.files.length > 0;
      var hasReply = replyInput && replyInput.value;
      var text = input.value.trim();
      if (!hasFile && !hasReply && text) {
        event.preventDefault();
        var sent = socket.sendEvent("message.new", { content: text });
        if (sent) {
          input.value = "";
          window.clearTimeout(draftTimeout);
          socket.sendEvent("typing.stop", {});
        } else {
          var failedId = "failed-" + Date.now();
          appendMessage({
            id: failedId,
            sender_id: currentUserId,
            content: text,
            status: "failed",
            created_at: new Date().toISOString(),
          });
          if (window.RinoChat.OfflineQueue) {
            window.RinoChat.OfflineQueue.enqueue(conversationId, text, failedId);
          }
          input.value = "";
          if (window.RinoChat.toast) {
            window.RinoChat.toast("Hors-ligne : message mis en file d'attente (resync auto).", "info");
          }
        }
      }
    });
  }
})();
