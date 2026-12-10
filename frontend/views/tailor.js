/* Tailor Resume view: paste a JD, get a tailored resume + cover letter + match score + ATS report. */
(function () {
  const { el, toast, loadingLine, emptyState, scoreRing, chip } = window.ui;

  function resultCard(result) {
    const mk = el("div", { class: "card" }, [
      el("h3", {}, ["Match"]),
      el("div", { class: "score-wrap" }, [
        scoreRing(result.match_score, result.match_label),
        el("div", {}, [
          el("p", {}, [
            el("strong", {}, [String(result.matched_keywords.length)]),
            " matched keywords, ",
            el("strong", {}, [String(result.gaps.length)]),
            " gaps.",
          ]),
          el("div", { class: "chip-list" }, result.matched_keywords.map((k) => chip(k))),
          result.gaps.length ? el("div", { class: "chip-list" }, result.gaps.map((k) => chip(k, true))) : null,
        ]),
      ]),
      result.rejected_rewrites > 0
        ? el("p", { class: "muted" }, [`Note: ${result.rejected_rewrites} AI rewrite(s) were discarded because they would have added facts not in your profile; your original wording was kept instead.`])
        : null,
    ]);

    const atsCard = el("div", { class: "card" }, [
      el("h3", {}, [`ATS check — ${result.ats.score}/100`]),
      el("ul", {}, result.ats.issues.length
        ? result.ats.issues.map((i) => el("li", {}, [`[${i.severity}] ${i.message}`]))
        : [el("li", {}, ["No issues found."])]),
    ]);

    function entrySection(title, entries) {
      if (!entries.length) return null;
      return el("div", {}, [
        el("h4", {}, [title]),
        ...entries.map((e) => el("div", { style: "margin-bottom:10px;" }, [
          el("div", {}, [el("strong", {}, [e.heading]), e.dates ? el("span", { class: "muted" }, [`  ·  ${e.dates}`]) : null]),
          e.subheading ? el("div", { class: "muted" }, [e.subheading]) : null,
          el("ul", {}, e.bullets.map((b) => el("li", {}, [b]))),
        ])),
      ]);
    }

    const r = result.resume;
    const resumeCard = el("div", { class: "card" }, [
      el("div", { class: "topbar" }, [
        el("h3", {}, ["Tailored resume"]),
        el("div", { class: "btn-row", style: "margin:0;" }, [
          el("button", { class: "btn btn-sm", onclick: () => api.download(`/export/resume/${result.id}.pdf`, "resume.pdf").catch((e) => toast(e.message, true)) }, ["Download PDF"]),
          el("button", { class: "btn btn-sm", onclick: () => api.download(`/export/resume/${result.id}.docx`, "resume.docx").catch((e) => toast(e.message, true)) }, ["Download DOCX"]),
        ]),
      ]),
      el("p", {}, [el("strong", {}, [r.basics.name])]),
      el("p", { class: "muted" }, [[r.basics.email, r.basics.phone, r.basics.location].filter(Boolean).join(" · ")]),
      r.summary ? el("p", {}, [r.summary]) : null,
      entrySection("Experience", r.experience),
      entrySection("Projects", r.projects),
      entrySection("Education", r.education),
      r.skills.length ? el("div", {}, [el("h4", {}, ["Skills"]), ...r.skills.filter(g => g.items.length).map((g) => el("p", {}, [el("strong", {}, [g.category + ": "]), g.items.join(", ")]))]) : null,
    ]);

    const letterCard = el("div", { class: "card" }, [
      el("div", { class: "topbar" }, [
        el("h3", {}, ["Cover letter"]),
        el("div", { class: "btn-row", style: "margin:0;" }, [
          el("button", { class: "btn btn-sm", onclick: () => api.download(`/export/cover-letter/${result.id}.pdf`, "cover_letter.pdf").catch((e) => toast(e.message, true)) }, ["Download PDF"]),
          el("button", { class: "btn btn-sm", onclick: () => api.download(`/export/cover-letter/${result.id}.docx`, "cover_letter.docx").catch((e) => toast(e.message, true)) }, ["Download DOCX"]),
        ]),
      ]),
      el("pre", { style: "white-space:pre-wrap; font-family:inherit; margin:0;" }, [result.cover_letter]),
    ]);

    return el("div", {}, [mk, atsCard, resumeCard, letterCard]);
  }

  async function renderTailorView(root) {
    root.innerHTML = "";
    root.appendChild(el("div", { class: "topbar" }, [el("h1", {}, ["Tailor Resume"])]));
    root.appendChild(el("p", { class: "muted" }, ["Paste a job description. We retrieve your most relevant experience, rephrase bullets to match it, and never invent anything you haven't done."]));

    const companyInput = el("input", { type: "text", placeholder: "e.g. Google" });
    const roleInput = el("input", { type: "text", placeholder: "e.g. AI/ML Engineer Intern" });
    const jdInput = el("textarea", { placeholder: "Paste the full job description here…", style: "min-height:180px;" });

    const form = el("div", { class: "card" }, [
      el("div", { class: "field-row" }, [
        el("div", {}, [el("label", {}, ["Company"]), companyInput]),
        el("div", {}, [el("label", {}, ["Role"]), roleInput]),
      ]),
      el("label", {}, ["Job description"]),
      jdInput,
      el("div", { class: "btn-row" }, [
        (() => { const b = el("button", { class: "btn btn-primary", onclick: generate }, ["Generate tailored resume"]); genBtn = b; return b; })(),
      ]),
    ]);
    var genBtn;
    root.appendChild(form);

    const resultsRoot = el("div", {});
    root.appendChild(resultsRoot);

    async function loadVersions() {
      try {
        const versions = await api.get("/tailor/versions");
        resultsRoot.innerHTML = "";
        if (!versions.length) {
          resultsRoot.appendChild(emptyState("\u{1F4C4}", "No tailored resumes yet — paste a job description above to generate your first one."));
          return;
        }
        const list = el("div", { class: "card" }, [
          el("h3", {}, ["Previous versions"]),
          el("table", {}, [
            el("tr", {}, [el("th", {}, ["Company"]), el("th", {}, ["Role"]), el("th", {}, ["Match"]), el("th", {}, [""])]),
            ...versions.map((v) => el("tr", {}, [
              el("td", {}, [v.company || "—"]),
              el("td", {}, [v.role || "—"]),
              el("td", {}, [v.match_score + "%"]),
              el("td", {}, [el("button", { class: "btn btn-sm", onclick: () => viewVersion(v.id) }, ["View"])]),
            ])),
          ]),
        ]);
        resultsRoot.appendChild(list);
      } catch (e) {
        toast(e.message, true);
      }
    }

    async function viewVersion(id) {
      resultsRoot.innerHTML = "";
      resultsRoot.appendChild(loadingLine("Loading…"));
      try {
        const result = await api.get(`/tailor/versions/${id}`);
        resultsRoot.innerHTML = "";
        resultsRoot.appendChild(el("button", { class: "btn btn-sm", onclick: loadVersions }, ["← Back to versions"]));
        resultsRoot.appendChild(resultCard(result));
      } catch (e) {
        toast(e.message, true);
        loadVersions();
      }
    }

    async function generate() {
      if (jdInput.value.trim().length < 30) {
        toast("Paste a fuller job description (at least a few sentences).", true);
        return;
      }
      genBtn.disabled = true;
      genBtn.textContent = "Reading the JD…";
      resultsRoot.innerHTML = "";
      resultsRoot.appendChild(loadingLine("Matching your profile and tailoring bullets — this can take a few seconds…"));
      try {
        const result = await api.post("/tailor", {
          jd_text: jdInput.value, company: companyInput.value, role: roleInput.value,
        });
        resultsRoot.innerHTML = "";
        resultsRoot.appendChild(el("button", { class: "btn btn-sm", onclick: loadVersions }, ["← Back to versions"]));
        resultsRoot.appendChild(resultCard(result));
        toast("Tailored resume ready.");
      } catch (e) {
        resultsRoot.innerHTML = "";
        toast(e.message, true);
        loadVersions();
      } finally {
        genBtn.disabled = false;
        genBtn.textContent = "Generate tailored resume";
      }
    }

    loadVersions();
  }

  window.views = window.views || {};
  window.views.tailor = renderTailorView;
})();
