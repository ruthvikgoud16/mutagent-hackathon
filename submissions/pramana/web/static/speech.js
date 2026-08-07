/**
 * ChatGPT-style voice orb: tap → listen → trust gate → speak → listen again.
 * Mic volume drives orb motion. No text chat UI.
 */
(() => {
  const SpeechRecognition =
    window.SpeechRecognition || window.webkitSpeechRecognition || null;

  const state = {
    mode: "idle", // idle | listening | thinking | speaking
    session: false,
    recognition: null,
    audioCtx: null,
    analyser: null,
    micStream: null,
    raf: 0,
    level: 0,
    onFinal: null,
    onState: null,
  };

  const orb = () => document.getElementById("orb");
  const caption = () => document.getElementById("caption");
  const heard = () => document.getElementById("heard");
  const endBtn = () => document.getElementById("end-call");

  function setCaption(text) {
    const el = caption();
    if (el) el.textContent = text;
  }

  function setHeard(text, show) {
    const el = heard();
    if (!el) return;
    if (!show || !text) {
      el.hidden = true;
      el.textContent = "";
      return;
    }
    el.hidden = false;
    el.textContent = text;
  }

  function setMode(mode) {
    state.mode = mode;
    const el = orb();
    if (el) el.dataset.state = mode;
    document.body.dataset.voice = mode;
    if (typeof state.onState === "function") state.onState(mode);

    if (mode === "idle") setCaption(state.session ? "Tap to keep talking" : "Tap the orb to talk");
    if (mode === "listening") setCaption("Listening…");
    if (mode === "thinking") setCaption("Checking evidence…");
    if (mode === "speaking") setCaption("Speaking…");
  }

  async function ensureMicAnalyser() {
    if (state.analyser) return;
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true },
    });
    state.micStream = stream;
    const Ctx = window.AudioContext || window.webkitAudioContext;
    state.audioCtx = new Ctx();
    const source = state.audioCtx.createMediaStreamSource(stream);
    state.analyser = state.audioCtx.createAnalyser();
    state.analyser.fftSize = 256;
    source.connect(state.analyser);
    pumpLevel();
  }

  function pumpLevel() {
    cancelAnimationFrame(state.raf);
    const data = new Uint8Array(state.analyser ? state.analyser.frequencyBinCount : 0);
    const tick = () => {
      let level = 0.08;
      if (state.analyser && (state.mode === "listening" || state.mode === "speaking")) {
        state.analyser.getByteFrequencyData(data);
        let sum = 0;
        for (let i = 0; i < data.length; i++) sum += data[i];
        level = Math.min(1, (sum / data.length / 255) * 2.2);
      } else if (state.mode === "speaking") {
        level = 0.35 + Math.sin(Date.now() / 120) * 0.15;
      } else if (state.mode === "thinking") {
        level = 0.22 + Math.sin(Date.now() / 280) * 0.08;
      }
      state.level = level;
      const el = orb();
      if (el) el.style.setProperty("--level", level.toFixed(3));
      drawWave(level);
      state.raf = requestAnimationFrame(tick);
    };
    tick();
  }

  function drawWave(level) {
    const canvas = document.getElementById("orb-wave");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    const cx = w / 2;
    const cy = h / 2;
    ctx.clearRect(0, 0, w, h);
    if (state.mode === "idle") return;

    const rings = state.mode === "listening" ? 3 : 2;
    for (let i = 0; i < rings; i++) {
      const t = (Date.now() / 700 + i * 0.33) % 1;
      const r = 70 + t * (55 + level * 70) + i * 10;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.strokeStyle =
        state.mode === "listening"
          ? `rgba(31, 111, 106, ${0.35 * (1 - t)})`
          : state.mode === "speaking"
            ? `rgba(196, 92, 42, ${0.4 * (1 - t)})`
            : `rgba(26, 42, 50, ${0.2 * (1 - t)})`;
      ctx.lineWidth = 2;
      ctx.stroke();
    }
  }

  function stopSpeaking() {
    if (window.speechSynthesis) speechSynthesis.cancel();
  }

  function stopListen() {
    if (state.recognition) {
      try {
        state.recognition.onresult = null;
        state.recognition.onend = null;
        state.recognition.onerror = null;
        state.recognition.abort();
      } catch (_) {
        /* ignore */
      }
      state.recognition = null;
    }
  }

  function endSession() {
    state.session = false;
    stopListen();
    stopSpeaking();
    setHeard("", false);
    setMode("idle");
    const end = endBtn();
    if (end) end.hidden = true;
  }

  function speak(text, { onEnd } = {}) {
    stopSpeaking();
    if (!window.speechSynthesis || !text) {
      if (onEnd) onEnd();
      return;
    }
    setMode("speaking");
    const utter = new SpeechSynthesisUtterance(String(text).slice(0, 1400));
    utter.rate = 1.04;
    utter.pitch = 1;
    const voices = speechSynthesis.getVoices();
    const preferred =
      voices.find((v) => /en/i.test(v.lang) && /samantha|google uk|karen|moira|female/i.test(v.name)) ||
      voices.find((v) => /^en(-|_)US/i.test(v.lang)) ||
      voices.find((v) => /^en/i.test(v.lang));
    if (preferred) utter.voice = preferred;

    utter.onend = () => {
      if (onEnd) onEnd();
    };
    utter.onerror = () => {
      if (onEnd) onEnd();
    };
    speechSynthesis.speak(utter);
  }

  async function startListen() {
    if (!SpeechRecognition) {
      setCaption("Use Chrome or Edge for voice.");
      return;
    }
    stopSpeaking();
    stopListen();
    try {
      await ensureMicAnalyser();
      if (state.audioCtx?.state === "suspended") await state.audioCtx.resume();
    } catch (_) {
      setCaption("Allow microphone access, then tap again.");
      setMode("idle");
      return;
    }

    state.session = true;
    const end = endBtn();
    if (end) end.hidden = false;

    const rec = new SpeechRecognition();
    state.recognition = rec;
    rec.lang = "en-US";
    rec.interimResults = true;
    rec.continuous = false;
    rec.maxAlternatives = 1;

    let finalText = "";
    setMode("listening");
    setHeard("", false);

    rec.onresult = (ev) => {
      let interim = "";
      for (let i = ev.resultIndex; i < ev.results.length; i++) {
        const t = ev.results[i][0].transcript;
        if (ev.results[i].isFinal) finalText += t;
        else interim += t;
      }
      const live = (finalText || interim).trim();
      if (live) setHeard(live, true);
    };

    rec.onerror = (ev) => {
      state.recognition = null;
      if (ev.error === "aborted") return;
      if (ev.error === "no-speech") {
        setCaption("Didn’t catch that — tap to try again");
        setMode("idle");
        return;
      }
      if (ev.error === "not-allowed") {
        setCaption("Microphone blocked in browser settings");
        setMode("idle");
        return;
      }
      setCaption(`Voice error: ${ev.error}`);
      setMode("idle");
    };

    rec.onend = () => {
      state.recognition = null;
      const cleaned = finalText.trim();
      if (!cleaned) {
        if (state.mode === "listening") {
          setCaption("Tap the orb and speak");
          setMode("idle");
        }
        return;
      }
      setHeard(cleaned, true);
      if (typeof state.onFinal === "function") state.onFinal(cleaned);
    };

    try {
      rec.start();
    } catch (err) {
      setCaption("Could not start mic — tap again");
      setMode("idle");
    }
  }

  function toggleOrb() {
    if (state.mode === "listening") {
      // User tapped to finish early — stop and finalize
      try {
        state.recognition?.stop();
      } catch (_) {
        /* ignore */
      }
      return;
    }
    if (state.mode === "speaking" || state.mode === "thinking") {
      stopSpeaking();
      startListen();
      return;
    }
    startListen();
  }

  function wireOrb() {
    const el = orb();
    if (!el) return;
    el.addEventListener("click", (e) => {
      e.preventDefault();
      toggleOrb();
    });
    endBtn()?.addEventListener("click", (e) => {
      e.preventDefault();
      endSession();
    });
    if (window.speechSynthesis) {
      speechSynthesis.getVoices();
      speechSynthesis.onvoiceschanged = () => speechSynthesis.getVoices();
    }
    setMode("idle");
    pumpLevel();
  }

  function speechLineForResult(data) {
    const status = (data.status || "").replaceAll("_", " ");
    const answer = (data.answer || "").trim();
    // Natural spoken line — status only when deny/refuse
    if (data.status === "denied") {
      return answer || "Access denied by the privacy policy.";
    }
    if (data.status === "refused") {
      return answer || "I do not have enough evidence to answer that.";
    }
    if (data.status === "redacted_answer") {
      return answer || "I can share a redacted answer only.";
    }
    return answer || `${status}.`;
  }

  window.PramanaSpeech = {
    state,
    wireOrb,
    startListen,
    endSession,
    stopSpeaking,
    speak,
    setMode,
    setCaption,
    setHeard,
    speechLineForResult,
    // legacy aliases
    wireMic: wireOrb,
    setVoiceStatus: setCaption,
    stopListen,
  };
})();
