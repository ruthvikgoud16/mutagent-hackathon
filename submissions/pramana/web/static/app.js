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
}

async function runAsk(query, { fromVoice = false } = {}) {
  const res = await fetch("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query: query.trim(),
      role: $("role").value,
      dept: $("dept").value,
      clearance: $("clearance").value,
      name: fromVoice ? "voice-operator" : "console-operator",
    }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Ask failed");
  return data;
}

async function onSubmit(event) {
  event.preventDefault();
  const btn = $("ask-btn");
  btn.disabled = true;
  window.PramanaSpeech?.stopSpeaking();
  $("form-hint").textContent = "Running privacy → retrieve → verify…";
  try {
    const data = await runAsk($("query").value);
    showResult(data);
    $("result").scrollIntoView({ behavior: "smooth", block: "start" });
    $("form-hint").textContent = "Trace written · same path Helix evaluates.";
  } catch (err) {
    $("form-hint").textContent = err.message || "Request failed";
  } finally {
    btn.disabled = false;
  }
}

async function askFromVoice(transcript) {
  const speech = window.PramanaSpeech;
  $("query").value = transcript;
  speech.setMode("thinking");
  try {
    const data = await runAsk(transcript, { fromVoice: true });
    showResult(data);
    const line = speech.speechLineForResult(data);
    speech.speak(line, {
      onEnd: () => {
        if (speech.state.session && $("voice-loop")?.checked) {
          setTimeout(() => speech.startListen(), 400);
        } else {
          speech.setMode("idle");
        }
      },
    });
  } catch (err) {
    const msg = err.message || "Request failed";
    speech.setCaption(msg);
    speech.speak(msg, {
      onEnd: () => speech.setMode("idle"),
    });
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
    window.PramanaSpeech.state.onFinal = askFromVoice;
    window.PramanaSpeech.wireOrb();
  }

  if (window.PramanaGuide) {
    window.PramanaGuide.wire();
    const ready = $("guide-ready");
    if (ready) {
      ready.textContent = meta.guide?.ready
        ? `Gemini ready · ${meta.guide.model}`
        : "Add GEMINI_API_KEY to .env.local and restart web server";
    }
  }
}

boot().catch((err) => {
  $("form-hint").textContent = err.message;
});
