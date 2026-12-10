/* Applications view: dashboard + tracker table with inline status pills. */
(function () {
  const { el, toast, loadingLine, emptyState, statusPill, STATUS_LABEL } = window.ui;
  const STATUSES = ["applied", "oa", "interview", "rejected", "offer"];

  function dashboardCard(d) {
    const maxCount = Math.max(1, ...d.timeline.map((t) => t.count));
    const bars = el("div", { class: "bars" }, d.timeline.map((t) =>
      el("div", { style: "display:flex;flex-direction:column;flex:1;align-items:center;" }, [
        el("div", { class: "bar", style: `height:${Math.round((t.count / maxCount) * 80)}px; width:100%;`, title: `${t.count} in ${t.month}` }),
        el("div", { class: "bar-label" }, [t.month.slice(2)]),
      ])
    ));
    return el("div", {}, [
      el("div", { class: "stat-row" }, [
        el("div", { class: "stat-tile" }, [el("div", { class: "n" }, [String(d.total)]), el("div", { class: "l" }, ["Total applications"])]),
        ...STATUSES.map((s) => el("div", { class: "stat-tile" }, [
          el("div", { class: "n" }, [String(d.by_status[s] || 0)]),
          el("div", { class: "l" }, [STATUS_LABEL[s]]),
        ])),
      ]),
      d.timeline.length ? el("div", { class: "card" }, [el("h3", {}, ["Applications over time"]), bars]) : null,
    ]);
  }

  async function renderApplicationsView(root) {
    root.innerHTML = "";
    root.appendChild(el("div", { class: "topbar" }, [el("h1", {}, ["Applications"])]));
    root.appendChild(loadingLine("Loading your tracker…"));

    let dashboard, apps;
    try {
      [dashboard, apps] = await Promise.all([api.get("/applications/dashboard"), api.get("/applications")]);
    } catch (e) {
      root.innerHTML = "";
      toast(e.message, true);
      return;
    }

    root.innerHTML = "";
    root.appendChild(el("div", { class: "topbar" }, [el("h1", {}, ["Applications"])]));
    root.appendChild(dashboardCard(dashboard));

    // Add-application form
    const company = el("input", { type: "text", placeholder: "Company" });
    const role = el("input", { type: "text", placeholder: "Role" });
    const jdLink = el("input", { type: "text", placeholder: "JD link (optional)" });
    const dateApplied = el("input", { type: "date", value: new Date().toISOString().slice(0, 10) });
    const statusSelect = el("select", {}, STATUSES.map((s) => el("option", { value: s }, [STATUS_LABEL[s]])));
    const addBtn = el("button", { class: "btn btn-primary", onclick: addApp }, ["Add application"]);

    root.appendChild(el("div", { class: "card" }, [
      el("h3", {}, ["Track a new application"]),
      el("div", { class: "grid-2" }, [
        el("div", {}, [el("label", {}, ["Company"]), company]),
        el("div", {}, [el("label", {}, ["Role"]), role]),
        el("div", {}, [el("label", {}, ["JD link"]), jdLink]),
        el("div", {}, [el("label", {}, ["Date applied"]), dateApplied]),
      ]),
      el("label", {}, ["Status"]),
      statusSelect,
      el("div", { class: "btn-row" }, [addBtn]),
    ]));

    const tableRoot = el("div", {});
    root.appendChild(tableRoot);

    function statusCycleMenu(app, cell) {
      cell.innerHTML = "";
      const select = el("select", {}, STATUSES.map((s) => el("option", { value: s, selected: s === app.status }, [STATUS_LABEL[s]])));
      select.onchange = async () => {
        try {
          await api.patch(`/applications/${app.id}`, { status: select.value });
          toast("Status updated.");
          renderApplicationsView(root);
        } catch (e) { toast(e.message, true); }
      };
      cell.appendChild(select);
    }

    function renderTable() {
      tableRoot.innerHTML = "";
      if (!apps.length) {
        tableRoot.appendChild(emptyState("\u{1F4CB}", "No applications tracked yet — add your first one above."));
        return;
      }
      const rows = apps.map((a) => {
        const statusCell = el("td", {});
        const pill = statusPill(a.status, () => statusCycleMenu(a, statusCell));
        statusCell.appendChild(pill);
        const delBtn = el("button", { class: "btn btn-ghost btn-sm btn-danger", onclick: () => removeApp(a.id) }, ["Delete"]);
        return el("tr", {}, [
          el("td", {}, [a.company]),
          el("td", {}, [a.role]),
          el("td", {}, [a.date_applied]),
          statusCell,
          el("td", {}, [a.notes || ""]),
          el("td", {}, [delBtn]),
        ]);
      });
      tableRoot.appendChild(el("div", { class: "card" }, [
        el("h3", {}, ["All applications"]),
        el("table", {}, [
          el("tr", {}, [el("th", {}, ["Company"]), el("th", {}, ["Role"]), el("th", {}, ["Applied"]), el("th", {}, ["Status"]), el("th", {}, ["Notes"]), el("th", {}, [""])]),
          ...rows,
        ]),
      ]));
    }
    renderTable();

    async function addApp() {
      if (!company.value.trim() || !role.value.trim()) { toast("Company and role are required.", true); return; }
      addBtn.disabled = true;
      try {
        await api.post("/applications", {
          company: company.value, role: role.value, jd_link: jdLink.value,
          date_applied: dateApplied.value, status: statusSelect.value,
        });
        toast("Application added.");
        renderApplicationsView(root);
      } catch (e) { toast(e.message, true); } finally { addBtn.disabled = false; }
    }

    async function removeApp(id) {
      try {
        await api.del(`/applications/${id}`);
        toast("Removed.");
        renderApplicationsView(root);
      } catch (e) { toast(e.message, true); }
    }
  }

  window.views = window.views || {};
  window.views.applications = renderApplicationsView;
})();
