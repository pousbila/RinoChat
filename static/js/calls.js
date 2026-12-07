/**
 * calls.js — Contrôleur WebRTC (audio, vidéo, partage d'écran & Huddles)
 * connecté à /ws/call/<conversation_id>/ (Django Channels).
 */
(function () {
  "use strict";
  const stage = document.querySelector("[data-rc-call-stage]");
  if (!stage) return;

  const convId = stage.getAttribute("data-conversation-id");
  const callType = stage.getAttribute("data-call-type") || "audio";
  const stunUrl = stage.getAttribute("data-stun-url") || "stun:stun.l.google.com:19302";
  const localVideo = stage.querySelector("[data-rc-local-video]");
  const remoteVideo = stage.querySelector("[data-rc-remote-video]");
  const statusEl = stage.querySelector("[data-rc-call-status]");
  const startBtn = stage.querySelector("[data-rc-call-connect]");
  const muteBtn = stage.querySelector("[data-rc-call-mute]");
  const screenBtn = stage.querySelector("[data-rc-call-screen]");
  const hangupBtn = stage.querySelector("[data-rc-call-hangup]");

  let pc = null;
  let ws = null;
  let localStream = null;
  let isMuted = false;

  function setStatus(txt) {
    if (statusEl) statusEl.textContent = txt;
  }

  function sendSignal(type, payload) {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type, payload }));
    }
  }

  async function initCall() {
    try {
      setStatus("Accès au micro/caméra…");
      localStream = await navigator.mediaDevices.getUserMedia({
        audio: true,
        video: callType === "video",
      });
      if (localVideo) localVideo.srcObject = localStream;

      pc = new RTCPeerConnection({ iceServers: [{ urls: stunUrl }] });
      localStream.getTracks().forEach((t) => pc.addTrack(t, localStream));

      pc.ontrack = (ev) => {
        if (remoteVideo && ev.streams[0]) {
          remoteVideo.srcObject = ev.streams[0];
          setStatus("Connecté en direct");
        }
      };
      pc.onicecandidate = (ev) => {
        if (ev.candidate) sendSignal("call.ice", { candidate: ev.candidate });
      };

      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(proto + "://" + window.location.host + "/ws/call/" + convId + "/");
      ws.onopen = async () => {
        setStatus("Signalisation prête — appel en cours…");
        const offer = await pc.createOffer();
        await pc.setLocalDescription(offer);
        sendSignal("call.offer", { sdp: offer });
      };
      ws.onmessage = async (ev) => {
        const msg = JSON.parse(ev.data);
        if (msg.type === "call.offer" && msg.payload && msg.payload.sdp) {
          await pc.setRemoteDescription(new RTCSessionDescription(msg.payload.sdp));
          const answer = await pc.createAnswer();
          await pc.setLocalDescription(answer);
          sendSignal("call.answer", { sdp: answer });
        } else if (msg.type === "call.answer" && msg.payload && msg.payload.sdp) {
          await pc.setRemoteDescription(new RTCSessionDescription(msg.payload.sdp));
          setStatus("Appel connecté");
        } else if (msg.type === "call.ice" && msg.payload && msg.payload.candidate) {
          await pc.addIceCandidate(new RTCIceCandidate(msg.payload.candidate));
        } else if (msg.type === "call.hangup") {
          setStatus("Correspondant déconnecté");
        }
      };
    } catch (err) {
      setStatus("Erreur micro/caméra : " + err.message);
    }
  }

  if (startBtn) startBtn.addEventListener("click", initCall);

  if (muteBtn) {
    muteBtn.addEventListener("click", () => {
      if (!localStream) return;
      isMuted = !isMuted;
      localStream.getAudioTracks().forEach((t) => (t.enabled = !isMuted));
      muteBtn.textContent = isMuted ? "Réactiver micro" : "Couper micro";
    });
  }

  if (screenBtn) {
    screenBtn.addEventListener("click", async () => {
      if (!pc || !navigator.mediaDevices.getDisplayMedia) return;
      try {
        const screen = await navigator.mediaDevices.getDisplayMedia({ video: true });
        const track = screen.getVideoTracks()[0];
        const sender = pc.getSenders().find((s) => s.track && s.track.kind === "video");
        if (sender) sender.replaceTrack(track);
        else pc.addTrack(track, screen);
        sendSignal("call.screen_share", { active: true });
        setStatus("Partage d'écran actif");
      } catch (e) {}
    });
  }

  if (hangupBtn) {
    hangupBtn.addEventListener("click", () => {
      sendSignal("call.hangup", {});
      if (pc) pc.close();
      if (ws) ws.close();
      if (localStream) localStream.getTracks().forEach((t) => t.stop());
      setStatus("Appel terminé");
    });
  }
})();
