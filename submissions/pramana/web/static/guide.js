/**
 * Architecture guide: Gemini Q&A + optional voice (separate from trust-gate orb).
 */
(() => {
  const SpeechRecognition =
    window.SpeechRecognition || window.webkitSpeechRecognition || null;

  const state = {
    mode: "idle",
    recognition: null,
    starting: false,
  };

  const $ = (id) => document.getElementById(id);

  function setCaption(t) {
    const el = $("guide-caption");
    if (el) el.textContent = t;
  }

  function setHeard(t, show) {
    const el = $("guide-heard");
    if (!el) return;
    if (!show || !t) {
      el.hidden = true;
      el.textContent = "";
      return;
    }
    el.hidden = false;
    el.textContent = t;
  }

  function setMode(mode) {
    state.mode = mode;
    const orb = $("guide-orb");
    if (orb) orb.dataset.state = mode;
  }

  function stopSpeaking() {
    try {
      window.speechSynthesis?.cancel();
    } catch (_) {
      /* ignore */
    }
  }

  function speak(text) {
    stopSpeaking();
    if (!window.speechSynthesis || !text) return;
    setMode("speaking");
    const utter = new SpeechSynthesisUtterance(String(text).slice(0, 1400));
    utter.rate = 1.02;
    const voices = speechSynthesis.getVoices() || [];
    const preferred =
      voices.find((v) => /en/i.test(v.lang) && /Google US English|Samantha/i.test(v.name)) ||
      voices.find((v) => /^en/i.test(v.lang));
    if (preferred) utter.voice = preferred;
    utter.onend = () => setMode("idle");
    utter.onerror = () => setMode("idle");
    setTimeout(() => speechSynthesis.speak(utter), 40);
  }

  async function askGuide(question) {
    setMode("thinking");
    setCaption("Gemini is thinking…");
    $("guide-q").value = question;
    try {
      const res = await fetch("/api/guide/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Guide failed");
      const answer = data.answer || "";
      $("guide-answer").textContent = answer;
      $("guide-answer-wrap").hidden = false;
      setCaption("Speaking architecture reply…");
      speak(answer);
      return answer;
    } catch (err) {
      const msg = err.message || "Guide failed";
      setCaption(msg);
      $("guide-answer").textContent = msg;
      $("guide-answer-wrap").hidden = false;
      setMode("idle");
      throw err;
    }
  }

  function startListen() {
    if (!SpeechRecognition) {
      setCaption("Voice needs Chrome / Edge — or type below");
      return;
    }
    if (state.starting || state.mode === "listening") return;
    stopSpeaking();
    state.starting = true;
    let finalText = "";
    const rec = new SpeechRecognition();
    state.recognition = rec;
    rec.lang = "en-US";
    rec.interimResults = true;
    rec.continuous = false;

    rec.onstart = () => {
      state.starting = false;
      setMode("listening");
      setCaption("Listening… ask about the architecture");
      setHeard("", false);
    };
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
      state.starting = false;
      state.recognition = null;
      if (ev.error === "aborted" || ev.error === "no-speech") {
        setCaption("Tap again or type your question");
        setMode("idle");
        return;
      }
      setCaption(ev.error === "not-allowed" ? "Allow microphone" : `Mic: ${ev.error}`);
      setMode("idle");
    };
    rec.onend = () => {
      state.starting = false;
      state.recognition = null;
      const q = finalText.trim();
      if (!q) {
        setMode("idle");
        return;
      }
      setHeard(q, true);
      askGuide(q).catch(() => {});
    };
    try {
      rec.start();
    } catch (_) {
      state.starting = false;
      setCaption("Could not start mic");
      setMode("idle");
    }
  }

  function wire() {
    $("guide-orb")?.addEventListener("click", (e) => {
      e.preventDefault();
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
      }
      startListen();
    });

    $("guide-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const q = $("guide-q").value.trim();
      if (!q) return;
      const btn = $("guide-btn");
      btn.disabled = true;
      try {
        await askGuide(q);
      } finally {
        btn.disabled = false;
      }
    });
  }

  window.PramanaGuide = { wire, askGuide, setCaption };
})();
