// Chat UI. Model output is always inserted with textContent (never as HTML),
// so a reply containing HTML/JS is shown as plain text (OWASP LLM05 / XSS).
(() => {
  const log = document.getElementById("chat-log");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-input");
  const sendBtn = document.getElementById("send-btn");
  const clearBtn = document.getElementById("clear-btn");
  const GREETING = "Hi! Ask me anything about Kamil's education, experience, projects or skills.";
  let history = [];
  let busy = false;

  function append(text, kind) {
    const div = document.createElement("div");
    div.className = "msg " + kind;
    div.textContent = text;
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
    return div;
  }

  async function ask(message) {
    if (busy) return;
    busy = true;
    sendBtn.disabled = true;
    append(message, "user");
    const pending = append("Thinking…", "bot pending");
    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, history }),
      });
      const data = await res.json().catch(() => ({}));
      pending.classList.remove("pending");
      if (!res.ok) {
        pending.className = "msg err";
        pending.textContent = data.error || "Request failed (HTTP " + res.status + ").";
      } else {
        pending.textContent = data.reply;
        history.push({ role: "user", content: message }, { role: "assistant", content: data.reply });
        history = history.slice(-6);
      }
    } catch (e) {
      pending.className = "msg err";
      pending.textContent = "Network error. The server may be waking up; try again in ~30 seconds.";
    } finally {
      busy = false;
      sendBtn.disabled = false;
      input.focus();
    }
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    ask(text);
  });
  clearBtn.addEventListener("click", () => {
    history = [];
    log.replaceChildren();
    append(GREETING, "bot");
  });
  document.querySelectorAll(".suggestions button").forEach((b) =>
    b.addEventListener("click", () => ask(b.dataset.q))
  );
  append(GREETING, "bot");
})();
