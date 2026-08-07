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

function renderPresets(presets) {
  const root = $("presets");
  root.innerHTML = "";
  presets.forEach((p) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = p.label;
    btn.addEventListener("click", () => {
      $("query").value = p.query;
      $("role").value = p.role;
      $("dept").value = p.dept;
      $("clearance").value = p.clearance;
      $("query").focus();
      $("console").scrollIntoView({ behavior: "smooth", block: "start" });
    });
    root.appendChild(btn);
  });
}

function showResult(data) {
  const plane = $("result");
  plane.hidden = false;
  plane.classList.remove("is-revealed");
  void plane.offsetWidth;
  plane.classList.add("is-revealed");

  const status = $("status");
  status.textContent = data.status.replaceAll("_", " ");
  status.dataset.kind = data.status;

  const conf = Number(data.confidence || 0);
  $("conf-val").textContent = `${conf}%`;
  $("conf-fill").style.width = `${Math.max(0, Math.min(100, conf))}%`;

  $("answer").textContent = data.answer || "—";
  $("explanation").textContent = data.explanation || "—";

  const cites = $("citations");
  cites.innerHTML = "";
  const list = data.citations || [];
  if (!list.length) {
    const li = document.createElement("li");
    li.textContent = "None (deny/refuse path)";
    cites.appendChild(li);
  } else {
    list.forEach((c) => {
      const li = document.createElement("li");
      li.textContent = c;
      cites.appendChild(li);
    });
  }

  const privacy = data.privacy || {};
  $("privacy").textContent = [
    `action: ${privacy.action || "—"}`,
    ...(privacy.reasons || []).slice(0, 3),
    privacy.redact_fields?.length
      ? `redact: ${privacy.redact_fields.join(", ")}`
      : null,
  ]
    .filter(Boolean)
    .join("\n");

  $("audit").textContent = JSON.stringify(data.audit || {}, null, 2);
  plane.scrollIntoView({ behavior: "smooth", block: "start" });
}

function maybeSpeakResult(data) {
  const speech = window.PramanaSpeech;
  if (!speech) return;
  const speakOut = $("speak-out")?.checked;
  if (!speakOut) return;

  const line = speech.speechLineForResult(data);
  speech.setVoiceStatus("Speaking gated response…");
  speech.speak(line, {
    onEnd: () => {
      speech.setVoiceStatus("Ready — hold mic to ask again.");
      if ($("voice-loop")?.checked) {
        setTimeout(() => speech.startListen(), 450);
      }
    },
  });
}

async function onSubmit(event) {
  event.preventDefault();
  const btn = $("ask-btn");
  btn.disabled = true;
  window.PramanaSpeech?.stopSpeaking();
  $("form-hint").textContent = "Running privacy → retrieve → verify…";
  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query: $("query").value.trim(),
        role: $("role").value,
        dept: $("dept").value,
        clearance: $("clearance").value,
        name: "console-operator",
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Ask failed");
    showResult(data);
    $("form-hint").textContent = "Trace written · same path Helix evaluates.";
    maybeSpeakResult(data);
  } catch (err) {
    $("form-hint").textContent = err.message || "Request failed";
    window.PramanaSpeech?.setVoiceStatus(err.message || "Request failed");
  } finally {
    btn.disabled = false;
  }
}

async function boot() {
  const meta = await loadMeta();
  fillSelect($("role"), meta.roles, "employee");
  fillSelect($("dept"), meta.depts, "hr");
  fillSelect($("clearance"), meta.clearances, "L2");
  renderPresets(meta.presets || []);
  $("ask-form").addEventListener("submit", onSubmit);

  if (window.PramanaSpeech) {
    window.PramanaSpeech.wireMic();
    if (meta.speech?.groq_whisper) {
      window.PramanaSpeech.setVoiceStatus(
        "Speech ready — browser STT, Groq Whisper fallback available."
      );
    }
  }
}

boot().catch((err) => {
  $("form-hint").textContent = err.message;
});
