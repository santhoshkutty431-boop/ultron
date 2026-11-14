const API_URL = "http://127.0.0.1:8001/api/v1/command-centre/chat";

const messagesContainer = document.getElementById("messagesContainer");
const commandInput = document.getElementById("commandInput");
const sendBtn = document.getElementById("sendBtn");
const micBtn = document.getElementById("micBtn");
const voiceBanner = document.getElementById("voiceBanner");

let isRecognizing = false;
let recognition = null;

// =============================================================================
// SPEECH RECOGNITION (MIC VOICE INPUT)
// =============================================================================
if ("webkitSpeechRecognition" in window || "SpeechRecognition" in window) {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  recognition = new SpeechRec();
  recognition.continuous = false;
  recognition.interimResults = true;
  recognition.lang = "en-US";

  recognition.onstart = () => {
    isRecognizing = true;
    micBtn.classList.add("active");
    voiceBanner.classList.remove("hidden");
  };

  recognition.onresult = (event) => {
    let transcript = "";
    for (let i = event.resultIndex; i < event.results.length; ++i) {
      transcript += event.results[i][0].transcript;
    }
    commandInput.value = transcript;
  };

  recognition.onerror = (event) => {
    console.warn("Speech recognition error:", event.error);
    stopRecognition();
  };

  recognition.onend = () => {
    stopRecognition();
    if (commandInput.value.trim()) {
      handleSend();
    }
  };
} else {
  micBtn.style.display = "none";
}

function stopRecognition() {
  isRecognizing = false;
  micBtn.classList.remove("active");
  voiceBanner.classList.add("hidden");
}

micBtn?.addEventListener("click", () => {
  if (!recognition) return;
  if (isRecognizing) {
    recognition.stop();
  } else {
    try {
      recognition.start();
    } catch (e) {
      console.warn("Recognition already started", e);
    }
  }
});

// =============================================================================
// CHAT & MISSION EXECUTION
// =============================================================================
function appendMessage(role, text, meta = {}) {
  const msgEl = document.createElement("div");
  msgEl.className = `message ${role}`;

  const avatar = document.createElement("div");
  avatar.className = "avatar";
  avatar.textContent = role === "user" ? "Y" : "U";

  const bubble = document.createElement("div");
  bubble.className = "bubble";

  if (meta.trace) {
    const trace = document.createElement("div");
    trace.className = "trace-box";
    trace.textContent = meta.trace;
    bubble.appendChild(trace);
  }

  const p = document.createElement("p");
  p.innerHTML = formatMarkdown(text);
  bubble.appendChild(p);

  msgEl.appendChild(avatar);
  msgEl.appendChild(bubble);
  messagesContainer.appendChild(msgEl);
  messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

function formatMarkdown(text) {
  if (!text) return "";
  return text
    .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.*?)\*/g, "<em>$1</em>")
    .replace(/`([^`]+)`/g, "<code style='background:rgba(0,0,0,0.3);padding:1px 4px;border-radius:4px;'>$1</code>")
    .replace(/\n/g, "<br>");
}

async function handleSend(overrideText) {
  const text = overrideText || commandInput.value.trim();
  if (!text) return;

  appendMessage("user", text);
  if (!overrideText) commandInput.value = "";
  sendBtn.disabled = true;

  try {
    const response = await fetch(API_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: text,
        session_id: "extension_session"
      })
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: Failed to reach ULTRON Core`);
    }

    const data = await response.json();
    const reply = data.text || data.response || data.final_report || "Mission completed.";
    const trace = `[SPECIALIST: ${data.assigned_specialists?.[0] || 'specialist_software_engineering'}] • [VERDICT: ${data.quality_verdict || 'VERIFIED'}]`;

    appendMessage("assistant", reply, { trace });
  } catch (err) {
    appendMessage("assistant", `⚠️ **Execution Error**: ${err.message}. Ensure ULTRON Backend is running on port 8001.`);
  } finally {
    sendBtn.disabled = false;
  }
}

sendBtn.addEventListener("click", () => handleSend());

commandInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    handleSend();
  }
});

// Quick action pills
document.querySelectorAll(".quick-pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    const prompt = pill.getAttribute("data-prompt");
    if (prompt) handleSend(prompt);
  });
});
