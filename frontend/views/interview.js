/* Interview Prep view: ingest real interview experiences, generate grounded questions,
 * answer them, get structured feedback, and save the session. */
(function () {
  const { el, toast, loadingLine, emptyState } = window.ui;

  function renderIngestForm(onIngested) {
    const text = el("textarea", { placeholder: "Paste a real interview experience (from GeeksforGeeks, Reddit, or your own interview) — company, round structure, and any questions you remember.", style: "min-height:120px;" });
    const company = el("input", { type: "text", placeholder: "Company" });
    const role = el("input", { type: "text", placeholder: "Role" });
    const btn = el("button", { class: "btn btn-sm", onclick: submit }, ["Add to knowledge base"]);
    async function submit() {
      if (text.value.trim().length < 40) { toast("Paste a bit more detail — at least a few sentences.", true); return; }
      btn.disabled = true; btn.textContent = "Saving…";
      try {
        const r = await api.post("/interview/ingest", { text: text.value, company: company.value, role: role.value });
        toast(r.duplicate ? "Already have this one." : "Added to your interview knowledge base.");
        text.value = "";
        onIngested && onIngested();
      } catch (e) { toast(e.message, true); } finally { btn.disabled = false; btn.textContent = "Add to knowledge base"; }
    }
    return el("div", { class: "card" }, [
      el("h3", {}, ["Add a real interview experience"]),
      el("p", { class: "muted" }, ["Questions are generated from experiences you add here — the more you add for a company, the more grounded the prep."]),
      el("div", { class: "field-row" }, [company, role]),
      el("label", {}, ["Experience text"]),
      text,
      el("div", { class: "btn-row" }, [btn]),
    ]);
  }

  function questionCard(q, index, jdText, onEvaluated) {
    const answer = el("textarea", { placeholder: "Type your answer…", style: "min-height:110px;" });
    const feedbackRoot = el("div", {});
    const btn = el("button", { class: "btn btn-sm btn-primary", onclick: evaluate }, ["Get feedback"]);
    let lastFeedback = null;

    async function evaluate() {
      if (!answer.value.trim()) { toast("Write an answer first.", true); return; }
      btn.disabled = true; btn.textContent = "Scoring…";
      feedbackRoot.innerHTML = "";
      feedbackRoot.appendChild(loadingLine("Evaluating your answer…"));
      try {
        const fb = await api.post("/interview/evaluate", {
          question: q.question, answer: answer.value, category: q.category, jd_text: jdText || "",
        });
        lastFeedback = fb;
        feedbackRoot.innerHTML = "";
        feedbackRoot.appendChild(el("div", { class: "card", style: "background:var(--accent-soft); border:none;" }, [
          el("p", {}, [el("strong", {}, [`Overall ${fb.overall}/10`]), `  ·  Clarity ${fb.clarity}  ·  Structure ${fb.structure}  ·  Technical ${fb.technical_accuracy}`]),
          fb.strengths.length ? el("div", {}, [el("strong", {}, ["Strengths: "]), fb.strengths.join(" ")]) : null,
          fb.improvements.length ? el("div", {}, [el("strong", {}, ["Improve: "]), fb.improvements.join(" ")]) : null,
          fb.improved_answer ? el("div", { style: "margin-top:6px;" }, [el("strong", {}, ["Suggested rewrite: "]), fb.improved_answer]) : null,
        ]));
        onEvaluated(index, { question: q.question, category: q.category, answer: answer.value, feedback: fb });
      } catch (e) { toast(e.message, true); feedbackRoot.innerHTML = ""; } finally { btn.disabled = false; btn.textContent = "Get feedback"; }
    }

    return el("div", { class: "card" }, [
      el("div", { class: "topbar" }, [
        el("h3", {}, [`Q${index + 1}. ${q.question}`]),
      ]),
      el("p", { class: "muted" }, [
        q.category + (q.grounded ? " · grounded in a real reported interview" : " · generic for this role"),
      ]),
      answer,
      el("div", { class: "btn-row" }, [btn]),
      feedbackRoot,
    ]);
  }

  async function renderInterviewView(root) {
    root.innerHTML = "";
    root.appendChild(el("div", { class: "topbar" }, [el("h1", {}, ["Interview Prep"])]));

    const ingestWrap = el("div", {});
    ingestWrap.appendChild(renderIngestForm());
    root.appendChild(ingestWrap);

    const companyInput = el("input", { type: "text", placeholder: "Company" });
    const roleInput = el("input", { type: "text", placeholder: "Role" });
    const jdInput = el("textarea", { placeholder: "Paste the job description for this prep session…", style: "min-height:120px;" });
    const countInput = el("input", { type: "text", value: "8", style: "max-width:70px;" });
    const genBtn = el("button", { class: "btn btn-primary", onclick: generateQuestions }, ["Generate questions"]);

    root.appendChild(el("div", { class: "card" }, [
      el("h3", {}, ["Start a prep session"]),
      el("div", { class: "field-row" }, [companyInput, roleInput, el("div", {}, [el("label", {}, ["# Questions"]), countInput])]),
      el("label", {}, ["Job description"]),
      jdInput,
      el("div", { class: "btn-row" }, [genBtn]),
    ]));

    const sessionRoot = el("div", {});
    root.appendChild(sessionRoot);

    let currentQA = {};
    let currentQuestions = [];

    async function generateQuestions() {
      if (jdInput.value.trim().length < 30) { toast("Paste a fuller job description.", true); return; }
      genBtn.disabled = true; genBtn.textContent = "Finding grounded questions…";
      sessionRoot.innerHTML = "";
      sessionRoot.appendChild(loadingLine("Retrieving similar real interview experiences…"));
      try {
        const count = Math.max(3, Math.min(25, parseInt(countInput.value, 10) || 8));
        const qs = await api.post("/interview/questions", {
          jd_text: jdInput.value, company: companyInput.value, role: roleInput.value, count,
        });
        currentQuestions = qs;
        currentQA = {};
        sessionRoot.innerHTML = "";
        qs.forEach((q, i) => sessionRoot.appendChild(questionCard(q, i, jdInput.value, (idx, qa) => { currentQA[idx] = qa; })));
        const saveBtn = el("button", { class: "btn btn-primary", onclick: saveSession }, ["Save session"]);
        sessionRoot.appendChild(el("div", { class: "btn-row" }, [saveBtn]));
      } catch (e) {
        toast(e.message, true);
        sessionRoot.innerHTML = "";
      } finally {
        genBtn.disabled = false; genBtn.textContent = "Generate questions";
      }
    }

    async function saveSession() {
      const qa = Object.values(currentQA);
      if (!qa.length) { toast("Answer at least one question before saving.", true); return; }
      try {
        await api.post("/interview/sessions", { company: companyInput.value, role: roleInput.value, qa });
        toast("Session saved — see your score history below.");
        loadHistory();
      } catch (e) { toast(e.message, true); }
    }

    const historyRoot = el("div", {});
    root.appendChild(historyRoot);

    async function loadHistory() {
      try {
        const sessions = await api.get("/interview/sessions");
        historyRoot.innerHTML = "";
        if (!sessions.length) {
          historyRoot.appendChild(emptyState("\u{1F4AC}", "No prep sessions saved yet — generate and answer some questions above."));
          return;
        }
        historyRoot.appendChild(el("div", { class: "card" }, [
          el("h3", {}, ["Session history"]),
          el("table", {}, [
            el("tr", {}, [el("th", {}, ["Date"]), el("th", {}, ["Company"]), el("th", {}, ["Role"]), el("th", {}, ["Score"])]),
            ...sessions.map((s) => el("tr", {}, [
              el("td", {}, [new Date(s.created_at).toLocaleDateString()]),
              el("td", {}, [s.company || "—"]),
              el("td", {}, [s.role || "—"]),
              el("td", {}, [s.overall_score + "/10"]),
            ])),
          ]),
        ]));
      } catch (e) { toast(e.message, true); }
    }
    loadHistory();
  }

  window.views = window.views || {};
  window.views.interview = renderInterviewView;
})();
