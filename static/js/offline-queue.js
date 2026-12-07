/**
 * offline-queue.js — File d'attente hors-ligne IndexedDB (V2.3).
 * Stocke les messages envoyés hors connexion (point rouge) et les resynchronise
 * automatiquement dès le retour du réseau (événement `online`).
 */
(function () {
  "use strict";
  const DB_NAME = "rinochat_offline_v2";
  const STORE = "outbox";

  function openDb() {
    return new Promise((resolve, reject) => {
      if (!window.indexedDB) return reject(new Error("IndexedDB indisponible"));
      const req = window.indexedDB.open(DB_NAME, 1);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains(STORE)) {
          db.createObjectStore(STORE, { keyPath: "id" });
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  }

  function getCookie(name) {
    const m = document.cookie.match("(^|;)\\s*" + name + "\\s*=\\s*([^;]+)");
    return m ? decodeURIComponent(m.pop()) : "";
  }

  async function enqueueOfflineMessage(conversationId, content, tempId) {
    try {
      const db = await openDb();
      const tx = db.transaction(STORE, "readwrite");
      tx.objectStore(STORE).put({
        id: tempId || "off-" + Date.now(),
        conversationId,
        content,
        createdAt: new Date().toISOString(),
      });
    } catch (e) {}
  }

  async function flushOfflineQueue() {
    if (!navigator.onLine) return;
    try {
      const db = await openDb();
      const items = await new Promise((resolve, reject) => {
        const tx = db.transaction(STORE, "readonly");
        const req = tx.objectStore(STORE).getAll();
        req.onsuccess = () => resolve(req.result || []);
        req.onerror = () => reject(req.error);
      });
      for (const item of items) {
        const res = await fetch("/api/chat/conversations/" + item.conversationId + "/messages/", {
          method: "POST",
          credentials: "same-origin",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": getCookie("csrftoken"),
          },
          body: JSON.stringify({ content: item.content }),
        });
        if (res.ok) {
          const delTx = db.transaction(STORE, "readwrite");
          delTx.objectStore(STORE).delete(item.id);
          const holder = document.querySelector('[data-msg-status-holder="' + item.id + '"]');
          if (holder) {
            holder.innerHTML = '<span class="rc-msg-dot rc-msg-dot--sent" title="Envoyé (resynchronisé)"></span>';
          }
        }
      }
    } catch (e) {}
  }

  window.addEventListener("online", flushOfflineQueue);
  window.RinoChat = window.RinoChat || {};
  window.RinoChat.OfflineQueue = { enqueue: enqueueOfflineMessage, flush: flushOfflineQueue };
})();
