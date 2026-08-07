/**
 * Voice section: tap orb → STT → /api/ask → TTS.
 * Kept separate from the text console; does not take over the whole site.
 */
(() => {
  const SpeechRecognition =
    window.SpeechRecognition || window.webkitSpeechRecognition || null;

  const state = {
    mode: "idle",
    session: false,
    recognition: null,
    starting: false,
    onFinal: null,
  };

  const $ = (id) => document.getElementById(id);

  function setCaption(text) {
    const el = $("caption");
    if (el) el.textContent = text;
  }

  function setHeard(text, show) {
    const el = $("heard");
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
    const orb = $("orb");
    if (orb) orb.dataset.state = mode;
    if (mode === "idle") {
      setCaption(state.session ? "Tap orb to talk again" : "Tap orb to talk · Chrome / Edge");
    } else if (mode === "listening") setCaption("Listening… speak now");
    else if (mode === "thinking") setCaption("Checking evidence…");
    else if (mode === "speaking") setCaption("Speaking reply…");
  }

  function stopSpeaking() {
    try {
      window.speechSynthesis?.cancel();
    } catch (_) {
      /* ignore */
    }
  }

  function stopListen() {
    const rec = state.recognition;
    state.recognition = null;
    if (!rec) return;
    try {
      rec.onresult = null;
      rec.onerror = null;
      rec.onend = null;
      rec.abort();
    } catch (_) {
      /* ignore */
    }
  }

  function endSession() {
    state.session = false;
    state.starting = false;
    stopListen();
    stopSpeaking();
    setHeard("", false);
    setMode("idle");
    const end = $("end-call");
    if (end) end.hidden = true;
  }

  function speak(text, { onEnd } = {}) {
    stopSpeaking();
    if (!window.speechSynthesis || !text) {
      if (onEnd) onEnd();
      return;
    }
    setMode("speaking");

    // Chrome sometimes needs a tick after cancel
    const run = () => {
      const utter = new SpeechSynthesisUtterance(String(text).slice(0, 1400));
      utter.rate = 1.02;
      utter.pitch = 1;
      const voices = speechSynthesis.getVoices() || [];
      const preferred =
        voices.find((v) => /en/i.test(v.lang) && /Google US English|Samantha|Karen/i.test(v.name)) ||
        voices.find((v) => /^en(-|_)US/i.test(v.lang)) ||
        voices.find((v) => /^en/i.test(v.lang));
      if (preferred) utter.voice = preferred;
      utter.onend = () => onEnd && onEnd();
      utter.onerror = () => onEnd && onEnd();
      speechSynthesis.speak(utter);
    };
    setTimeout(run, 60);
  }

  function startListen() {
    if (state.starting || state.mode === "listening") return;
    if (!SpeechRecognition) {
      setCaption("Voice needs Chrome or Edge on this device");
      return;
    }

    stopSpeaking();
    stopListen();
    state.starting = true;
    state.session = true;
    const end = $("end-call");
    if (end) end.hidden = false;

    let finalText = "";
    const rec = new SpeechRecognition();
    state.recognition = rec;
    rec.lang = "en-US";
    rec.interimResults = true;
    rec.continuous = false;
    rec.maxAlternatives = 1;

    rec.onstart = () => {
      state.starting = false;
      setMode("listening");
      setHeard("", false);
    };

    rec.onresult = (event) => {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const piece = event.results[i][0].transcript;
        if (event.results[i].isFinal) finalText += piece;
        else interim += piece;
      }
      const live = (finalText || interim).trim();
      if (live) setHeard(live, true);
    };

    rec.onerror = (event) => {
      state.starting = false;
      state.recognition = null;
      if (event.error === "aborted") return;
      if (event.error === "no-speech") {
        setCaption("No speech heard — tap orb and try again");
        setMode("idle");
        return;
      }
      if (event.error === "not-allowed") {
        setCaption("Allow microphone in the browser address bar");
        setMode("idle");
        return;
      }
      setCaption(`Mic error: ${event.error}`);
      setMode("idle");
    };

    rec.onend = () => {
      state.starting = false;
      state.recognition = null;
      const cleaned = finalText.trim();
      if (!cleaned) {
        if (state.mode === "listening") {
          setCaption("Tap orb and speak clearly");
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
      state.starting = false;
      state.recognition = null;
      // InvalidStateError = already started; retry once
      setTimeout(() => {
        try {
          const again = new SpeechRecognition();
          state.recognition = again;
          again.lang = "en-US";
          again.interimResults = true;
          again.continuous = false;
          again.onstart = () => {
            state.starting = false;
            setMode("listening");
          };
          again.onresult = rec.onresult;
          again.onerror = rec.onerror;
          again.onend = rec.onend;
          again.start();
        } catch (e2) {
          setCaption("Could not start mic — refresh and allow permissions");
          setMode("idle");
        }
      }, 250);
    }
  }

  function toggleOrb() {
    if (state.mode === "listening") {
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
    const orb = $("orb");
    if (!orb) return;
    orb.addEventListener("click", (e) => {
      e.preventDefault();
      toggleOrb();
    });
    $("end-call")?.addEventListener("click", (e) => {
      e.preventDefault();
      endSession();
    });
    if (window.speechSynthesis) {
      speechSynthesis.getVoices();
      speechSynthesis.onvoiceschanged = () => speechSynthesis.getVoices();
    }
    if (!SpeechRecognition) {
      setCaption("Voice needs Chrome or Edge");
      orb.disabled = true;
    } else {
      setMode("idle");
    }
  }

  function speechLineForResult(data) {
    const answer = (data.answer || "").trim();
    if (data.status === "denied") return answer || "Access denied by the privacy policy.";
    if (data.status === "refused") return answer || "I do not have enough evidence to answer that.";
    if (data.status === "redacted_answer") return answer || "I can only share a redacted answer.";
    return answer || "Done.";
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
    setVoiceStatus: setCaption,
    wireMic: wireOrb,
  };
})();
