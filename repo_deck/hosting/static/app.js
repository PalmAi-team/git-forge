const tokenStorageKey = "repoDeckToken";
const usernameStorageKey = "repoDeckUsername";
let token = sessionStorage.getItem(tokenStorageKey);
let authMode = "login";

const authPanel = document.querySelector("#auth-panel");
const accountPanel = document.querySelector("#account-panel");
const authForm = document.querySelector("#auth-form");
const authMessage = document.querySelector("#auth-message");
const repoMessage = document.querySelector("#repo-message");
const repoList = document.querySelector("#repo-list");

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body) headers.set("Content-Type", "application/json");
  const response = await fetch(path, { ...options, headers });
  if (response.status === 204) return null;
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401) clearSession();
    throw new Error(payload.detail || `Request failed (${response.status})`);
  }
  return payload;
}

function showMessage(element, message, isError = false) {
  element.textContent = message;
  element.classList.toggle("error", isError);
}

function clearSession() {
  token = null;
  sessionStorage.removeItem(tokenStorageKey);
  sessionStorage.removeItem(usernameStorageKey);
  updateAccountView();
}

function updateAccountView() {
  const username = sessionStorage.getItem(usernameStorageKey);
  const signedIn = Boolean(token && username);
  authPanel.hidden = signedIn;
  accountPanel.hidden = !signedIn;
  document.querySelector("#account-status").textContent = signedIn
    ? `Signed in as ${username}`
    : "Public repositories";
  document.querySelector("#signed-in-user").textContent = username || "";
}

function setAuthMode(mode) {
  authMode = mode;
  const registering = mode === "register";
  document.querySelector("#auth-title").textContent = registering ? "Create account" : "Sign in";
  document.querySelector("#auth-submit").textContent = registering ? "Create account" : "Sign in";
  document.querySelector("#login-mode").classList.toggle("active", !registering);
  document.querySelector("#register-mode").classList.toggle("active", registering);
  document.querySelector("#password").autocomplete = registering ? "new-password" : "current-password";
  showMessage(authMessage, "");
}

function makeRepositoryCard(repository) {
  const card = document.createElement("article");
  card.className = "repo-card";

  const heading = document.createElement("div");
  heading.className = "repo-heading";
  const title = document.createElement("span");
  title.className = "repo-title";
  title.textContent = `${repository.owner}/${repository.name}`;
  const visibility = document.createElement("span");
  visibility.className = "visibility";
  visibility.textContent = repository.visibility;
  heading.append(title, visibility);
  card.append(heading);

  const description = document.createElement("p");
  description.className = "repo-description";
  description.textContent = repository.description || "No description provided.";
  card.append(description);

  const cloneRow = document.createElement("div");
  cloneRow.className = "clone-row";
  const cloneInput = document.createElement("input");
  cloneInput.className = "clone-url";
  cloneInput.readOnly = true;
  cloneInput.setAttribute("aria-label", "Clone URL");
  cloneInput.value = new URL(repository.clone_url, window.location.origin).toString();
  const copyButton = document.createElement("button");
  copyButton.type = "button";
  copyButton.className = "button copy-button";
  copyButton.textContent = "Copy clone URL";
  copyButton.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(cloneInput.value);
      copyButton.textContent = "Copied";
    } catch {
      cloneInput.select();
      document.execCommand("copy");
      copyButton.textContent = "Copied";
    }
    window.setTimeout(() => { copyButton.textContent = "Copy clone URL"; }, 1400);
  });
  cloneRow.append(cloneInput, copyButton);
  card.append(cloneRow);
  return card;
}

async function loadRepositories() {
  repoList.replaceChildren();
  const loading = document.createElement("p");
  loading.className = "empty-state";
  loading.textContent = "Loading repositories…";
  repoList.append(loading);

  try {
    const repositories = await request("/api/repos");
    document.querySelector("#repo-count").textContent = String(repositories.length);
    repoList.replaceChildren();
    if (!repositories.length) {
      const empty = document.createElement("p");
      empty.className = "empty-state";
      empty.textContent = "No repositories yet. Sign in to create one.";
      repoList.append(empty);
      return;
    }
    repositories.forEach((repository) => repoList.append(makeRepositoryCard(repository)));
  } catch (error) {
    document.querySelector("#repo-count").textContent = "";
    repoList.replaceChildren();
    const problem = document.createElement("p");
    problem.className = "empty-state";
    problem.textContent = error.message;
    repoList.append(problem);
  }
}

document.querySelector("#login-mode").addEventListener("click", () => setAuthMode("login"));
document.querySelector("#register-mode").addEventListener("click", () => setAuthMode("register"));

authForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData(authForm);
  showMessage(authMessage, authMode === "register" ? "Creating account…" : "Signing in…");
  try {
    const result = await request(`/api/auth/${authMode === "register" ? "register" : "login"}`, {
      method: "POST",
      body: JSON.stringify({
        username: form.get("username"),
        password: form.get("password"),
      }),
    });
    token = result.token;
    sessionStorage.setItem(tokenStorageKey, token);
    sessionStorage.setItem(usernameStorageKey, result.user.username);
    authForm.reset();
    updateAccountView();
    showMessage(authMessage, "");
    await loadRepositories();
  } catch (error) {
    showMessage(authMessage, error.message, true);
  }
});

document.querySelector("#logout").addEventListener("click", async () => {
  try {
    await request("/api/auth/logout", { method: "POST" });
  } catch {
    // The local session is cleared even when the server session has already expired.
  }
  clearSession();
  await loadRepositories();
});

document.querySelector("#repo-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  showMessage(repoMessage, "Creating repository…");
  try {
    await request("/api/repos", {
      method: "POST",
      body: JSON.stringify({
        name: form.get("name"),
        description: form.get("description"),
        visibility: form.get("visibility"),
      }),
    });
    event.currentTarget.reset();
    showMessage(repoMessage, "Repository created.");
    await loadRepositories();
  } catch (error) {
    showMessage(repoMessage, error.message, true);
  }
});

async function initialize() {
  updateAccountView();
  if (token) {
    try {
      const user = await request("/api/me");
      sessionStorage.setItem(usernameStorageKey, user.username);
    } catch {
      clearSession();
    }
  }
  updateAccountView();
  await loadRepositories();
}

initialize();
