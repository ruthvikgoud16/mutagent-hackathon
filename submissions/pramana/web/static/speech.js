/**
 * PRAMĀṆA speech-to-speech: browser STT → trust gate → browser TTS.
 * Optional Groq Whisper fallback via /api/speech/transcribe when Web Speech is missing.
 */
(() => {
  const SpeechRecognition =
    window.SpeechRecognition || window.webkitSpeechRecognition || null;

  const state = {
    listening: false,
    recognition: null,
    mediaRecorder: null,
    chunks: [],
    autoSubmit: true,
    onTranscript: null,
    onListeningChange: null,
    onSpeakStart: null,
    onSpeakEnd: null,
    onError: null,
  };

  function setVoiceStatus(msg) {
    const el = document.getElementById("voice-status");
    if (el) el.textContent = msg;
  }

  function notifyListen(on) {
    state.listening = on;
    const btn = document.getElementById("mic-btn");
    if (btn) {
      btn.classList.toggle("is-listening", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
      const label = btn.querySelector(".mic-label");
      if (label) label.textContent = on ? "Listening…" : "Hold to speak";
    }
    document.body.classList.toggle("is-listening", on);
    if (typeof state.onListeningChange === "function") state.onListeningChange(on);
  }

  function stopSpeaking() {
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    const stop = document.getElementById("stop-speech");
    if (stop) stop.hidden = true;
  }

  function speak(text, { onEnd } = {}) {
    stopSpeaking();
    if (!window.speechSynthesis || !text) {
      if (onEnd) onEnd();
      return;
    }
    const utter = new SpeechSynthesisUtterance(String(text).slice(0, 1200));
    utter.rate = 1.02;
    utter.pitch = 1;
    const voices = speechSynthesis.getVoices();
    const preferred =
      voices.find((v) => /en(-|_)?(US|GB|IN)/i.test(v.lang) && /female|samantha|google/i.test(v.name)) ||
      voices.find((v) => /^en/i.test(v.lang));
    if (preferred) utter.voice = preferred;

    const stop = document.getElementById("stop-speech");
    if (stop) stop.hidden = false;
    if (typeof state.onSpeakStart === "function") state.onSpeakStart();

    utter.onend = () => {
      if (stop) stop.hidden = true;
      if (typeof state.onSpeakEnd === "function") state.onSpeakEnd();
      if (onEnd) onEnd();
    };
    utter.onerror = () => {
      if (stop) stop.hidden = true;
      if (onEnd) onEnd();
    };
    speechSynthesis.speak(utter);
  }

  function handleFinalTranscript(text) {
    const cleaned = (text || "").trim();
    if (!cleaned) {
      setVoiceStatus("No speech detected — try again.");
      return;
    }
    const query = document.getElementById("query");
    if (query) query.value = cleaned;
    setVoiceStatus(`Heard: “${cleaned.slice(0, 80)}${cleaned.length > 80 ? "…" : ""}”`);
    if (typeof state.onTranscript === "function") state.onTranscript(cleaned);
    if (state.autoSubmit) {
      const form = document.getElementById("ask-form");
      if (form) form.requestSubmit();
    }
  }

  function startBrowserListen() {
    if (!SpeechRecognition) return false;
    stopSpeaking();
    const rec = new SpeechRecognition();
    state.recognition = rec;
    rec.lang = "en-US";
    rec.interimResults = true;
    rec.continuous = false;
    rec.maxAlternatives = 1;

    rec.onstart = () => {
      notifyListen(true);
      setVoiceStatus("Listening — ask your enterprise question.");
    };
    rec.onerror = (ev) => {
      notifyListen(false);
      const msg =
        ev.error === "not-allowed"
          ? "Microphone blocked — allow mic access in the browser."
          : `Speech error: ${ev.error}`;
      setVoiceStatus(msg);
      if (typeof state.onError === "function") state.onError(msg);
    };
    rec.onend = () => notifyListen(false);
    rec.onresult = (ev) => {
      let interim = "";
      let finalText = "";
      for (let i = ev.resultIndex; i < ev.results.length; i++) {
        const t = ev.results[i][0].transcript;
        if (ev.results[i].isFinal) finalText += t;
        else interim += t;
      }
      if (interim) setVoiceStatus(`Hearing… ${interim}`);
      if (finalText) handleFinalTranscript(finalText);
    };
    rec.start();
    return true;
  }

  function stopBrowserListen() {
    if (state.recognition) {
      try {
        state.recognition.stop();
      } catch (_) {
        /* ignore */
      }
      state.recognition = null;
    }
    notifyListen(false);
  }

  async function startMediaFallback() {
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setVoiceStatus("Speech recognition unavailable in this browser.");
      return false;
    }
    stopSpeaking();
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
      ? "audio/webm;codecs=opus"
      : "audio/webm";
    const rec = new MediaRecorder(stream, { mimeType: mime });
    state.mediaRecorder = rec;
    state.chunks = [];
    rec.ondataavailable = (e) => {
      if (e.data.size) state.chunks.push(e.data);
    };
    rec.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      notifyListen(false);
      const blob = new Blob(state.chunks, { type: mime });
      state.chunks = [];
      if (blob.size < 800) {
        setVoiceStatus("Recording too short — hold a bit longer.");
        return;
      }
      setVoiceStatus("Transcribing with Groq Whisper…");
      try {
        const fd = new FormData();
        fd.append("audio", blob, "utterance.webm");
        const res = await fetch("/api/speech/transcribe", { method: "POST", body: fd });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Transcribe failed");
        handleFinalTranscript(data.text || "");
      } catch (err) {
        setVoiceStatus(err.message || "Transcription failed");
      }
    };
    rec.start();
    notifyListen(true);
    setVoiceStatus("Recording… release to send through trust gate.");
    return true;
  }

  function stopMediaFallback() {
    if (state.mediaRecorder && state.mediaRecorder.state !== "inactive") {
      state.mediaRecorder.stop();
    }
    state.mediaRecorder = null;
  }

  async function startListen() {
    if (state.listening) return;
    if (startBrowserListen()) return;
    try {
      await startMediaFallback();
    } catch (err) {
      setVoiceStatus(err.message || "Microphone unavailable");
    }
  }

  function stopListen() {
    stopBrowserListen();
    stopMediaFallback();
  }

  function speechLineForResult(data) {
    const status = (data.status || "").replaceAll("_", " ");
    const answer = (data.answer || "").trim();
    if (!answer) return `${status}.`;
    return `${status}. ${answer}`;
  }

  function wireMic() {
    const btn = document.getElementById("mic-btn");
    if (!btn) return;

    const pressStart = (e) => {
      e.preventDefault();
      startListen();
    };
    const pressEnd = (e) => {
      e.preventDefault();
      // Browser STT usually finalizes on silence; media fallback needs explicit stop
      if (state.mediaRecorder) stopMediaFallback();
      else if (state.recognition) stopBrowserListen();
    };

    btn.addEventListener("mousedown", pressStart);
    btn.addEventListener("mouseup", pressEnd);
    btn.addEventListener("mouseleave", () => {
      if (state.listening) pressEnd(new Event("mouseup"));
    });
    btn.addEventListener("touchstart", pressStart, { passive: false });
    btn.addEventListener("touchend", pressEnd);

    // Click toggle for accessibility (tap once to start/stop)
    btn.addEventListener("click", (e) => {
      // Ignore synthetic click after mouseup hold
      if (e.detail === 0) return;
    });
    btn.addEventListener("keydown", (e) => {
      if (e.key === " " || e.key === "Enter") {
        e.preventDefault();
        if (state.listening) stopListen();
        else startListen();
      }
    });

    const stop = document.getElementById("stop-speech");
    if (stop) stop.addEventListener("click", () => stopSpeaking());

    // Warm voices list
    if (window.speechSynthesis) speechSynthesis.getVoices();
  }

  window.PramanaSpeech = {
    state,
    startListen,
    stopListen,
    stopSpeaking,
    speak,
    speechLineForResult,
    setVoiceStatus,
    wireMic,
  };
})();
