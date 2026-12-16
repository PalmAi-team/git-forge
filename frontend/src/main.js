import "./style.css";

const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/+$/, "");
const tokenKey = "repoDeckDeckPilotToken";
const usernameKey = "repoDeckDeckPilotUsername";
let token = sessionStorage.getItem(tokenKey);

const health = document.querySelector("#health");
const account = document.querySelector("#account");
const output = document.querySelector("#output");
const authMessage = document.querySelector("#auth-message");
const chatMessage = document.querySelector("#chat-message");

function showMessage(target, text, error = false) {
  target.textContent = text;
  target.classList.toggle("error", error);
}

function showAccount() {
  const username = token ? sessionStorage.getItem(usernameKey) : null;
  account.textContent = username ? `Signed in as ${username}` : "Not signed in";
}

async function checkHealth() {
  try {
    const response = await fetch(`${API_URL}/api/ai/health`);
    const result = await response.json();
    health.textContent = result.status === "online"
      ? `AI online · ${result.model}`
      : `AI offline · ${result.model}`;
    health.classList.toggle("offline", result.status !== "online");
    if (result.status !== "online" && result.setup_instructions) {
      health.title = result.setup_instructions;
    }
  } catch {
    health.textContent = "AI provider status unavailable";
    health.classList.add("offline");
  }
}

document.querySelector("#auth-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  showMessage(authMessage, "Signing in…");
  try {
    const response = await fetch(`${API_URL}/api/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: form.get("username"),
        password: form.get("password"),
      }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Sign-in failed.");
    token = result.token;
    sessionStorage.setItem(tokenKey, token);
    sessionStorage.setItem(usernameKey, result.user.username);
    showAccount();
    showMessage(authMessage, "Signed in. The token stays in this browser session.");
    event.currentTarget.elements.password.value = "";
  } catch (error) {
    showMessage(authMessage, error.message, true);
  }
});

function readSseEvent(block) {
  let eventName = "message";
  const data = [];
  for (const line of block.split(/\r?\n/)) {
    if (line.startsWith("event:")) eventName = line.slice(6).trim();
    if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
  }
  return { eventName, data: data.join("\n") };
}

async function streamResponse(response) {
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || `Request failed (${response.status})`);
  }
  if (!response.body) throw new Error("Streaming response body is unavailable.");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let pending = "";
  let receivedText = false;
  while (true) {
    const { value, done } = await reader.read();
    pending += decoder.decode(value || new Uint8Array(), { stream: !done });
    let boundary;
    while ((boundary = pending.search(/\r?\n\r?\n/)) >= 0) {
      const block = pending.slice(0, boundary);
      const separator = pending.slice(boundary).match(/^\r?\n\r?\n/)[0];
      pending = pending.slice(boundary + separator.length);
      const event = readSseEvent(block);
      if (!event.data || event.data === "[DONE]") continue;
      const payload = JSON.parse(event.data);
      if (eventNameIsError(event.eventName)) throw new Error(payload.error || "AI provider failed.");
      if (typeof payload.token === "string") {
        if (!receivedText) output.textContent = "";
        receivedText = true;
        output.textContent += payload.token;
      }
    }
    if (done) break;
  }
  if (!receivedText) output.textContent = "The provider returned no text.";
}

function eventNameIsError(name) {
  return name === "error";
}

document.querySelector("#chat-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!token) {
    showMessage(chatMessage, "Sign in before using DeckPilot.", true);
    return;
  }
  const form = new FormData(event.currentTarget);
  const payload = {
    owner: form.get("owner"),
    repository: form.get("repository"),
    mode: form.get("mode"),
    active_file: form.get("active_file") || null,
    instruction: form.get("instruction") || "",
    traceback: form.get("traceback") || "",
    staged_diff: form.get("staged_diff") || null,
  };
  const start = form.get("selection_start");
  const end = form.get("selection_end");
  if (start) payload.selection_start = Number(start);
  if (end) payload.selection_end = Number(end);

  output.textContent = "";
  showMessage(chatMessage, "Gathering repository context and streaming tokens…");
  try {
    const response = await fetch(`${API_URL}/api/ai/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });
    await streamResponse(response);
    showMessage(chatMessage, "Response complete.");
  } catch (error) {
    showMessage(chatMessage, error.message, true);
    if (!output.textContent) output.textContent = "No response received.";
  }
});

document.querySelector("#clear").addEventListener("click", () => {
  output.textContent = "";
  showMessage(chatMessage, "");
});

showAccount();
checkHealth();
