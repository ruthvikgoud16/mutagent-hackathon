const $ = (id) => document.getElementById(id);

async function loadMeta() {
  const res = await fetch("/api/meta");
  if (!res.ok) throw new Error("Failed to load meta");
  return res.json();
}

function fillSelect(el, values, selected) {
  el.innerHTML = values
    .map((v) => `<option value="${v}" ${v === selected ? "selected" : ""}>${v}</option>`)
    .join("");
}

async function askVoice(query) {
  const speech = window.PramanaSpeech;
  speech.setMode("thinking");
  speech.setCaption("Checking evidence…");
  $("query").value = query;

  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query: query.trim(),
        role: $("role").value,
        dept: $("dept").value,
        clearance: $("clearance").value,
        name: "voice-operator",
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Ask failed");

    // Keep result hooks updated for traces/debug, but voice is primary
    $("status").textContent = data.status;
    $("answer").textContent = data.answer || "";
    $("explanation").textContent = data.explanation || "";

    const line = speech.speechLineForResult(data);
    speech.setHeard("", false);
    speech.speak(line, {
      onEnd: () => {
        // Continuous human↔agent loop
        if (speech.state.session) {
          setTimeout(() => speech.startListen(), 350);
        } else {
          speech.setMode("idle");
        }
      },
    });
  } catch (err) {
    const msg = err.message || "Something went wrong";
    speech.setCaption(msg);
    speech.speak(msg, {
      onEnd: () => {
        if (speech.state.session) setTimeout(() => speech.startListen(), 400);
        else speech.setMode("idle");
      },
    });
  }
}

async function boot() {
  const meta = await loadMeta();
  fillSelect($("role"), meta.roles, "employee");
  fillSelect($("dept"), meta.depts, "hr");
  fillSelect($("clearance"), meta.clearances, "L2");

  const speech = window.PramanaSpeech;
  if (!speech) {
    $("caption").textContent = "Speech module failed to load";
    return;
  }

  speech.state.onFinal = (text) => askVoice(text);
  speech.wireOrb();

  // Warm greeting once voices are ready
  const greet = () => {
    /* silent until user taps — browser autoplay policy */
  };
  if (window.speechSynthesis) {
    speechSynthesis.onvoiceschanged = greet;
  }
}

boot().catch((err) => {
  const el = document.getElementById("caption");
  if (el) el.textContent = err.message;
});
