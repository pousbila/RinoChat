/**
 * websocket.js — Client WebSocket RinoChat avec reconnexion automatique (backoff)
 * et resynchronisation des messages manqués (PRD §2.2 / AGENT.md §6).
 */
(function () {
  "use strict";

  function RinoSocket(conversationId, handlers) {
    this.conversationId = conversationId;
    this.handlers = handlers || {};
    this.socket = null;
    this.retryDelay = 1000;
    this.maxRetryDelay = 15000;
    this.closedByUser = false;
    this.connect();
  }

  RinoSocket.prototype.connect = function () {
    var proto = window.location.protocol === "https:" ? "wss://" : "ws://";
    var url = proto + window.location.host + "/ws/chat/" + this.conversationId + "/";
    var self = this;

    this.socket = new WebSocket(url);

    this.socket.onopen = function () {
      self.retryDelay = 1000;
      if (self.handlers.onOpen) self.handlers.onOpen();
    };

    this.socket.onmessage = function (evt) {
      try {
        var data = JSON.parse(evt.data);
        if (self.handlers.onEvent) self.handlers.onEvent(data);
      } catch (e) {
        // Ignorer trames malformées
      }
    };

    this.socket.onclose = function () {
      if (self.closedByUser) return;
      window.setTimeout(function () {
        self.retryDelay = Math.min(self.retryDelay * 2, self.maxRetryDelay);
        self.connect();
      }, self.retryDelay);
    };
  };

  RinoSocket.prototype.sendEvent = function (type, payload) {
    if (!this.socket || this.socket.readyState !== WebSocket.OPEN) return false;
    this.socket.send(JSON.stringify({ type: type, payload: payload || {} }));
    return true;
  };

  RinoSocket.prototype.close = function () {
    this.closedByUser = true;
    if (this.socket) this.socket.close();
  };

  window.RinoChat = window.RinoChat || {};
  window.RinoChat.Socket = RinoSocket;
})();
