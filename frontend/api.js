/* Thin fetch wrapper around the FastAPI backend.
 * API_BASE is resolved at load time: same-origin "/api" in production (frontend and
 * backend served together or via a reverse proxy), or a local backend in dev.
 * Override by setting window.CAREER_COPILOT_API_BASE before this script loads,
 * or by saving a value in localStorage under "cc_api_base" (handy when the
 * static frontend and the API are deployed to different hosts, e.g. Vercel + Render).
 */
(function () {
  function resolveBase() {
    if (window.CAREER_COPILOT_API_BASE) return window.CAREER_COPILOT_API_BASE;
    try {
      const stored = localStorage.getItem("cc_api_base");
      if (stored) return stored;
    } catch (e) { /* storage unavailable (private mode) */ }
    if (location.hostname === "localhost" || location.hostname === "127.0.0.1") {
      // Match whichever loopback host the page itself was opened on. Hardcoding
      // "localhost" here while the page runs on 127.0.0.1 (or vice versa) would make
      // the frontend and API different origins/sites, silently breaking the
      // cookie-based login (a SameSite=Lax cookie isn't sent on a cross-site fetch).
      return `http://${location.hostname}:8000/api`;
    }
    return "/api";
  }

  const BASE = resolveBase();

  class APIError extends Error {
    constructor(message, status, detail) {
      super(message);
      this.status = status;
      this.detail = detail;
    }
  }

  async function request(method, path, body) {
    const opts = {
      method,
      headers: {},
      credentials: "include",
    };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    let res;
    try {
      res = await fetch(BASE + path, opts);
    } catch (e) {
      throw new APIError("Could not reach the server. Is the backend running?", 0, null);
    }
    if (res.status === 401) {
      window.dispatchEvent(new CustomEvent("cc:unauthorized"));
      throw new APIError("Session expired. Please log in again.", 401, null);
    }
    if (!res.ok) {
      let detail = null;
      try { detail = (await res.json()).detail; } catch (e) { /* no JSON body */ }
      throw new APIError(detail || `Request failed (${res.status})`, res.status, detail);
    }
    if (res.status === 204) return null;
    const ct = res.headers.get("content-type") || "";
    if (ct.includes("application/json")) return res.json();
    return res.blob();
  }

  async function download(path, suggestedName) {
    const res = await fetch(BASE + path, { credentials: "include" });
    if (!res.ok) throw new APIError(`Download failed (${res.status})`, res.status, null);
    const blob = await res.blob();
    const disposition = res.headers.get("content-disposition") || "";
    const match = /filename="([^"]+)"/.exec(disposition);
    const name = match ? match[1] : suggestedName;
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }

  window.api = {
    get: (p) => request("GET", p),
    post: (p, b) => request("POST", p, b ?? {}),
    put: (p, b) => request("PUT", p, b ?? {}),
    patch: (p, b) => request("PATCH", p, b ?? {}),
    del: (p) => request("DELETE", p),
    download,
    APIError,
    base: BASE,
  };
})();
