/* Small reusable UI pieces: toast, loading line, empty state, score ring, status pill. */
(function () {
  function toast(message, isError) {
    const el = document.getElementById("toast");
    el.textContent = message;
    el.className = "toast show" + (isError ? " error" : "");
    clearTimeout(el._t);
    el._t = setTimeout(() => el.classList.remove("show"), 3200);
  }

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === "class") node.className = v;
      else if (k === "html") node.innerHTML = v;
      else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2), v);
      else if (v !== false && v !== null && v !== undefined) node.setAttribute(k, v);
    }
    (children || []).forEach((c) => {
      if (c === null || c === undefined) return;
      node.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    });
    return node;
  }

  function loadingLine(text) {
    return el("div", { class: "loading-line" }, [
      el("div", { class: "spinner" }),
      el("span", {}, [text || "Working…"]),
    ]);
  }

  function emptyState(icon, text, actionLabel, onAction) {
    const children = [
      el("div", { class: "icon" }, [icon || "✨"]),
      el("p", {}, [text]),
    ];
    if (actionLabel) {
      children.push(el("button", { class: "btn btn-primary btn-sm", onclick: onAction }, [actionLabel]));
    }
    return el("div", { class: "empty-state" }, children);
  }

  function scoreRing(score, label) {
    const r = 46, c = 2 * Math.PI * r;
    const pct = Math.max(0, Math.min(100, score));
    const offset = c * (1 - pct / 100);
    const wrap = el("div", { class: "score-ring" }, [
      el("svg", { width: "108", height: "108", viewBox: "0 0 108 108", html:
        `<circle class="track" cx="54" cy="54" r="${r}"></circle>` +
        `<circle class="fill" cx="54" cy="54" r="${r}" stroke-dasharray="${c}" stroke-dashoffset="${offset}"></circle>`
      }),
      el("div", { class: "label" }, [
        el("div", { class: "num" }, [Math.round(pct) + "%"]),
        el("div", { class: "tag" }, [label || ""]),
      ]),
    ]);
    return wrap;
  }

  const STATUS_LABEL = { applied: "Applied", oa: "OA", interview: "Interview", rejected: "Rejected", offer: "Offer" };

  function statusPill(status, onClick) {
    const p = el("span", { class: "pill pill-" + status, onclick: onClick, role: "button", tabindex: "0" }, [
      el("span", { class: "dot" }),
      STATUS_LABEL[status] || status,
    ]);
    return p;
  }

  function chip(text, isGap) {
    return el("span", { class: "chip" + (isGap ? " gap" : "") }, [text]);
  }

  window.ui = { toast, el, loadingLine, emptyState, scoreRing, statusPill, chip, STATUS_LABEL };
})();
