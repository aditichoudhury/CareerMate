/* Profile view: one-time structured master-profile editor (form-based, not free text). */
(function () {
  const { el, toast, loadingLine } = window.ui;

  function emptyProfile() {
    return {
      basics: { name: "", email: "", phone: "", location: "", links: [], summary: "" },
      education: [], experience: [], projects: [], skills: [], certifications: [],
    };
  }

  function blankEducation() { return { institution: "", degree: "", field: "", start: "", end: "", gpa: "", details: [] }; }
  function blankExperience() { return { company: "", title: "", location: "", start: "", end: "", bullets: [] }; }
  function blankProject() { return { name: "", link: "", tech: [], bullets: [] }; }
  function blankSkillGroup() { return { category: "", items: [] }; }

  function bulletsEditor(list, onChange) {
    const wrap = el("div", { class: "bullets-list" });
    function render() {
      wrap.innerHTML = "";
      list.forEach((b, i) => {
        const input = el("input", { type: "text", value: b, placeholder: "Describe what you did and the outcome…" });
        input.addEventListener("input", () => { list[i] = input.value; onChange(); });
        const remove = el("button", { class: "btn btn-ghost btn-sm", type: "button", title: "Remove",
          onclick: () => { list.splice(i, 1); render(); onChange(); } }, ["✕"]);
        wrap.appendChild(el("div", { class: "bullet-row" }, [input, remove]));
      });
      wrap.appendChild(el("button", { class: "btn btn-sm", type: "button",
        onclick: () => { list.push(""); render(); onChange(); } }, ["+ Add bullet"]));
    }
    render();
    return wrap;
  }

  function tagInput(list, placeholder, onChange) {
    const input = el("input", { type: "text", placeholder: placeholder || "Add and press Enter" });
    const chips = el("div", { class: "chip-list" });
    function render() {
      chips.innerHTML = "";
      list.forEach((t, i) => {
        const c = el("span", { class: "chip" }, [t + " "]);
        const x = el("span", { style: "cursor:pointer;font-weight:700;", onclick: () => { list.splice(i, 1); render(); onChange(); } }, ["✕"]);
        c.appendChild(x);
        chips.appendChild(c);
      });
    }
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && input.value.trim()) {
        e.preventDefault();
        list.push(input.value.trim());
        input.value = "";
        render();
        onChange();
      }
    });
    render();
    return el("div", {}, [input, chips]);
  }

  function section(title, listGetter, blankFactory, renderEntry, onChange) {
    const body = el("div", {});
    function render() {
      body.innerHTML = "";
      const list = listGetter();
      list.forEach((item, i) => {
        const block = el("div", { class: "repeat-block" });
        block.appendChild(el("button", { class: "btn btn-ghost btn-sm remove-btn", type: "button",
          onclick: () => { list.splice(i, 1); render(); onChange(); } }, ["Remove"]));
        renderEntry(block, item, onChange);
        body.appendChild(block);
      });
      body.appendChild(el("button", { class: "btn btn-sm", type: "button",
        onclick: () => { list.push(blankFactory()); render(); onChange(); } }, ["+ Add " + title.toLowerCase().replace(/s$/, "")]));
    }
    render();
    return el("div", { class: "card" }, [el("h3", {}, [title]), body]);
  }

  async function renderProfileView(root) {
    root.innerHTML = "";
    root.appendChild(el("div", { class: "topbar" }, [el("h1", {}, ["Master Profile"])]));
    root.appendChild(loadingLine("Loading your profile…"));

    let data;
    try {
      data = await api.get("/profile");
    } catch (e) {
      toast(e.message, true);
      data = emptyProfile();
    }
    if (!data.basics) data = emptyProfile();

    let dirty = false;
    const markDirty = () => { dirty = true; saveBtn.disabled = false; saveBtn.textContent = "Save profile"; };

    root.innerHTML = "";
    root.appendChild(el("div", { class: "topbar" }, [
      el("h1", {}, ["Master Profile"]),
    ]));
    root.appendChild(el("p", { class: "muted" }, [
      "Enter your resume data once — education, experience, projects, skills and certifications. " +
      "This is what every tailored resume is generated from.",
    ]));

    // Basics
    const b = data.basics;
    const basicsCard = el("div", { class: "card" }, [
      el("h3", {}, ["Basics"]),
      el("div", { class: "grid-2" }, [
        el("div", {}, [el("label", {}, ["Full name"]), (() => { const i = el("input", { type: "text", value: b.name }); i.oninput = () => { b.name = i.value; markDirty(); }; return i; })()]),
        el("div", {}, [el("label", {}, ["Email"]), (() => { const i = el("input", { type: "email", value: b.email }); i.oninput = () => { b.email = i.value; markDirty(); }; return i; })()]),
        el("div", {}, [el("label", {}, ["Phone"]), (() => { const i = el("input", { type: "tel", value: b.phone }); i.oninput = () => { b.phone = i.value; markDirty(); }; return i; })()]),
        el("div", {}, [el("label", {}, ["Location"]), (() => { const i = el("input", { type: "text", value: b.location }); i.oninput = () => { b.location = i.value; markDirty(); }; return i; })()]),
      ]),
      el("label", {}, ["Links (LinkedIn, GitHub, portfolio)"]),
      tagInput(b.links, "Paste a URL and press Enter", markDirty),
      el("label", {}, ["Professional summary (optional — a tailored one can be generated per application)"]),
      (() => { const t = el("textarea", {}, [b.summary]); t.oninput = () => { b.summary = t.value; markDirty(); }; return t; })(),
    ]);
    root.appendChild(basicsCard);

    // Education
    root.appendChild(section("Education", () => data.education, blankEducation, (block, item) => {
      block.appendChild(el("div", { class: "grid-2" }, [
        labeledInput("Institution", item, "institution", markDirty),
        labeledInput("Degree", item, "degree", markDirty),
        labeledInput("Field of study", item, "field", markDirty),
        labeledInput("GPA / grade (optional)", item, "gpa", markDirty),
      ]));
      block.appendChild(el("div", { class: "field-row" }, [
        labeledInput("Start", item, "start", markDirty, "e.g. 2023"),
        labeledInput("End", item, "end", markDirty, "e.g. 2027 or Present"),
      ]));
      block.appendChild(el("label", {}, ["Details (coursework, honors — one per line)"]));
      block.appendChild(bulletsEditor(item.details, markDirty));
    }, markDirty));

    // Experience
    root.appendChild(section("Experience", () => data.experience, blankExperience, (block, item) => {
      block.appendChild(el("div", { class: "grid-2" }, [
        labeledInput("Title", item, "title", markDirty),
        labeledInput("Company", item, "company", markDirty),
        labeledInput("Location", item, "location", markDirty),
      ]));
      block.appendChild(el("div", { class: "field-row" }, [
        labeledInput("Start", item, "start", markDirty, "e.g. Jun 2026"),
        labeledInput("End", item, "end", markDirty, "e.g. Aug 2026 or Present"),
      ]));
      block.appendChild(el("label", {}, ["Bullet points (real outcomes — these are the only facts ever used in a tailored resume)"]));
      block.appendChild(bulletsEditor(item.bullets, markDirty));
    }, markDirty));

    // Projects
    root.appendChild(section("Projects", () => data.projects, blankProject, (block, item) => {
      block.appendChild(el("div", { class: "grid-2" }, [
        labeledInput("Project name", item, "name", markDirty),
        labeledInput("Link (optional)", item, "link", markDirty),
      ]));
      block.appendChild(el("label", {}, ["Technologies"]));
      block.appendChild(tagInput(item.tech, "e.g. Python, press Enter", markDirty));
      block.appendChild(el("label", {}, ["Bullet points"]));
      block.appendChild(bulletsEditor(item.bullets, markDirty));
    }, markDirty));

    // Skills
    root.appendChild(section("Skill groups", () => data.skills, blankSkillGroup, (block, item) => {
      block.appendChild(labeledInput("Category (e.g. Languages, AI/ML, Cloud)", item, "category", markDirty));
      block.appendChild(el("label", {}, ["Skills"]));
      block.appendChild(tagInput(item.items, "e.g. Python, press Enter", markDirty));
    }, markDirty));

    // Certifications
    const certCard = el("div", { class: "card" }, [
      el("h3", {}, ["Certifications"]),
      tagInput(data.certifications, "e.g. AWS Cloud Practitioner, press Enter", markDirty),
    ]);
    root.appendChild(certCard);

    const saveBar = el("div", { class: "btn-row" });
    var saveBtn = el("button", { class: "btn btn-primary", onclick: save }, ["Save profile"]);
    saveBar.appendChild(saveBtn);
    saveBar.appendChild(el("span", { class: "muted" }, ["Nothing is tailored until you save."]));
    root.appendChild(saveBar);

    async function save() {
      saveBtn.disabled = true;
      saveBtn.textContent = "Saving…";
      try {
        await api.put("/profile", data);
        toast("Profile saved.");
        dirty = false;
        saveBtn.textContent = "Saved ✓";
      } catch (e) {
        toast(e.message, true);
        saveBtn.disabled = false;
        saveBtn.textContent = "Save profile";
      }
    }

    function labeledInput(label, obj, key, onChange, placeholder) {
      const i = el("input", { type: "text", value: obj[key] || "", placeholder: placeholder || "" });
      i.oninput = () => { obj[key] = i.value; onChange(); };
      return el("div", {}, [el("label", {}, [label]), i]);
    }
  }

  window.views = window.views || {};
  window.views.profile = renderProfileView;
})();
