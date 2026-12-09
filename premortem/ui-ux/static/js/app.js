/* PreMortem front end. Progressive enhancement: every page works with plain forms; this file adds the fast paths.
   Sections: helpers · shell (theme, menus, toasts, shortcuts, confirm) · dashboard · new plan · intake autosave ·
   register · heatmap · board · run progress · health chart. */
(function () {
  "use strict";
  const $ = (s, el) => (el || document).querySelector(s);
  const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
  const csrf = () => ($('meta[name="csrf"]') || {}).content || "";
  const post = (url, data) => fetch(url, {
    method: "POST", credentials: "same-origin",
    headers: { "X-Requested-With": "fetch", "X-CSRFToken": csrf() },
    body: data instanceof FormData ? data : new URLSearchParams(data || {}),
  });
  const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  /* ------------------------------------------------------------------ toasts */
  function toast(text, kind) {
    let box = $(".toasts");
    if (!box) { box = document.createElement("div"); box.className = "toasts"; box.setAttribute("aria-live", "polite"); document.body.appendChild(box); }
    const t = document.createElement("div");
    t.className = "msg toast " + (kind || "info"); t.setAttribute("role", "status");
    t.innerHTML = "<span>" + esc(text) + '</span><button class="x" aria-label="Dismiss">✕</button>';
    box.appendChild(t);
    const kill = () => t.remove();
    $(".x", t).addEventListener("click", kill);
    setTimeout(kill, kind === "error" ? 9000 : 5500);
  }
  window.pmToast = toast;
  // Server-side flash messages become toasts too.
  $$("[data-flash]").forEach((el) => { toast(el.textContent.trim(), el.dataset.flash); el.remove(); });

  /* ------------------------------------------------------------------ theme, menus, mobile nav */
  const themeBtn = $("#theme-toggle");
  const setTheme = (t) => { document.documentElement.dataset.theme = t; try { localStorage.setItem("pm-theme", t); } catch (e) {} };
  if (themeBtn) themeBtn.addEventListener("click", () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
  const navBtn = $("#menu-btn");
  if (navBtn) navBtn.addEventListener("click", () => document.body.classList.toggle("nav-open"));
  document.addEventListener("click", (e) => {
    if (document.body.classList.contains("nav-open") && !e.target.closest(".sidebar") && !e.target.closest("#menu-btn")) document.body.classList.remove("nav-open");
    $$(".menu.open").forEach((m) => { if (!m.contains(e.target)) m.classList.remove("open"); });
    const tg = e.target.closest("[data-menu]");
    if (tg) { const m = tg.closest(".menu"); m.classList.toggle("open"); tg.setAttribute("aria-expanded", m.classList.contains("open")); }
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { $$(".menu.open").forEach((m) => m.classList.remove("open")); document.body.classList.remove("nav-open"); } });

  /* ------------------------------------------------------------------ keyboard shortcuts */
  let gPending = false;
  document.addEventListener("keydown", (e) => {
    if (e.metaKey || e.ctrlKey || e.altKey || /input|textarea|select/i.test((e.target.tagName || "")) || e.target.isContentEditable) return;
    if (e.key === "/") { const s = $('[data-search], input[type="search"]'); if (s) { e.preventDefault(); s.focus(); } return; }
    if (e.key === "?") { location.href = document.body.dataset.helpUrl || "/help/"; return; }
    if (gPending) { gPending = false; const t = { d: "dashboard", n: "new", h: "help" }[e.key]; const u = t && document.body.dataset["go" + t[0].toUpperCase() + t.slice(1)]; if (u) location.href = u; return; }
    if (e.key === "g") { gPending = true; setTimeout(() => (gPending = false), 900); }
    if (e.key === "n" && document.body.dataset.goNew) location.href = document.body.dataset.goNew;
  });

  /* ------------------------------------------------------------------ confirm dialog for destructive forms */
  let dlg;
  function confirmDialog(message, okLabel) {
    return new Promise((resolve) => {
      if (!dlg) {
        dlg = document.createElement("dialog");
        dlg.innerHTML = '<div class="dialog-head"><h2>Please confirm</h2></div><div class="dialog-body"><p id="cf-msg" style="margin:0"></p></div>' +
          '<div class="dialog-foot"><button class="btn" value="cancel">Cancel</button><button class="btn btn-solid-danger" value="ok" id="cf-ok">Confirm</button></div>';
        document.body.appendChild(dlg);
      }
      $("#cf-msg", dlg).textContent = message; $("#cf-ok", dlg).textContent = okLabel || "Confirm";
      const done = (v) => { dlg.close(); resolve(v); };
      dlg.onclick = (e) => { const b = e.target.closest("button"); if (b) done(b.value === "ok"); else if (e.target === dlg) done(false); };
      dlg.oncancel = () => resolve(false);
      dlg.showModal();
    });
  }
  document.addEventListener("submit", async (e) => {
    const f = e.target;
    if (f.dataset.confirm && !f.dataset.confirmed) {
      e.preventDefault();
      if (await confirmDialog(f.dataset.confirm, f.dataset.confirmLabel)) { f.dataset.confirmed = "1"; f.requestSubmit(); }
    } else if (f.classList.contains("run-form")) {
      const b = $("button[type=submit]", f); if (b) { b.disabled = true; b.innerHTML = '<span class="spinner"></span> Starting…'; }
    }
  });
  // selects that submit their form when changed
  document.addEventListener("change", (e) => { if (e.target.matches("[data-autosubmit]") && !e.target.closest("[data-live]")) e.target.form.submit(); });
  // password reveal
  $$("[data-pw-toggle]").forEach((b) => b.addEventListener("click", () => { const i = $("#" + b.dataset.pwToggle); i.type = i.type === "password" ? "text" : "password"; }));

  /* ------------------------------------------------------------------ dashboard: stat-card filters + search */
  const plans = $$("[data-plan-card]");
  if (plans.length) {
    let mode = "all"; const search = $("#plan-search");
    const apply = () => {
      const q = (search ? search.value : "").toLowerCase();
      let shown = 0;
      plans.forEach((c) => {
        const ok = (mode === "all" || (mode === "high" && +c.dataset.high > 0) || (mode === "due" && +c.dataset.due > 0) || (mode === "weak" && c.dataset.health !== "" && +c.dataset.health < 70))
          && (!q || c.dataset.name.includes(q));
        c.classList.toggle("hide", !ok); if (ok) shown++;
      });
      const none = $("#no-match"); if (none) none.classList.toggle("hide", shown > 0);
    };
    $$("[data-filter]").forEach((b) => b.addEventListener("click", () => {
      mode = b.classList.contains("pressed") ? "all" : b.dataset.filter;
      $$("[data-filter]").forEach((x) => x.classList.toggle("pressed", x.dataset.filter === mode && mode !== "all")); apply();
    }));
    if (search) search.addEventListener("input", apply);
  }

  /* ------------------------------------------------------------------ new plan: preview + disabled Continue */
  const tplData = $("#tpl-questions");
  if (tplData) {
    const qs = JSON.parse(tplData.textContent), list = $("#tpl-preview"), name = $("#id_name"), go = $("#continue-btn");
    const show = () => { const r = $('input[name="template"]:checked'); if (!r) return; list.innerHTML = (qs[r.value] || []).slice(0, 4).map((q) => "<li>" + esc(q) + "</li>").join(""); };
    const gate = () => { go.disabled = name.value.trim().length < 3; };
    $$('input[name="template"]').forEach((r) => r.addEventListener("change", show)); name.addEventListener("input", gate); show(); gate();
  }

  /* ------------------------------------------------------------------ intake autosave */
  const intake = $("#intake-form");
  if (intake && intake.dataset.autosave) {
    const status = $("#autosave-text");
    const save = debounce(async () => {
      const fd = new FormData(intake);
      status.textContent = "Saving…";
      try {
        const r = await post(intake.dataset.autosave, fd); const j = await r.json();
        status.textContent = j.ok ? "Saved automatically at " + j.time : "Could not autosave";
      } catch (e) { status.textContent = "Offline: will save when you press Next"; }
    }, 900);
    intake.addEventListener("input", save);
  }

  /* ------------------------------------------------------------------ risk register */
  const region = $("#register-region");
  if (region) {
    const form = $("#filters");
    const load = async (url) => {
      region.classList.add("loading");
      try {
        const html = await (await fetch(url, { credentials: "same-origin", headers: { "X-Requested-With": "fetch" } })).text();
        const doc = new DOMParser().parseFromString(html, "text/html"), fresh = $("#register-region", doc);
        if (fresh) { region.innerHTML = fresh.innerHTML; history.replaceState(null, "", url); const ex = $("#export-links", doc); if (ex) $("#export-links").innerHTML = ex.innerHTML; }
      } finally { region.classList.remove("loading"); }
    };
    const query = () => { const p = new URLSearchParams(new FormData(form)); [...p.keys()].forEach((k) => { if (!p.get(k) && k !== "sort") p.delete(k); }); return "?" + p.toString(); };
    if (form) {
      form.setAttribute("data-live", "1");
      const go = debounce(() => load(location.pathname + query()), 220);
      form.addEventListener("input", go); form.addEventListener("change", go);
      form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
    }
    region.addEventListener("click", (e) => {
      const a = e.target.closest("a[data-ajax]"); if (a) { e.preventDefault(); load(a.getAttribute("href")); return; }
      const t = e.target.closest(".risk-toggle");
      if (t) { const row = document.getElementById("why-" + t.dataset.code); const open = row.classList.toggle("hide") === false; t.setAttribute("aria-expanded", open); return; }
      const cell = e.target.closest(".cell-num"); if (cell) openPicker(cell);
    });
    region.addEventListener("change", async (e) => {
      const sel = e.target.closest("select[data-status-select]"); if (!sel) return;
      await saveRisk(sel.closest("tr"), { status: sel.value });
    });
    let pop;
    const closePop = () => { if (pop) { pop.remove(); pop = null; } };
    document.addEventListener("click", (e) => { if (pop && !e.target.closest(".edit-pop") && !e.target.closest(".cell-num")) closePop(); });
    function openPicker(btn) {
      closePop(); pop = document.createElement("div"); pop.className = "edit-pop"; pop.setAttribute("role", "listbox");
      for (let n = 1; n <= 5; n++) {
        const b = document.createElement("button"); b.type = "button"; b.textContent = n; if (+btn.textContent === n) b.className = "cur";
        b.addEventListener("click", async () => { closePop(); await saveRisk(btn.closest("tr"), { [btn.dataset.field]: n }); });
        pop.appendChild(b);
      }
      const r = btn.getBoundingClientRect(); document.body.appendChild(pop);
      pop.style.left = Math.max(8, r.left + scrollX - 60) + "px"; pop.style.top = r.bottom + scrollY + 6 + "px";
    }
    async function saveRisk(tr, change) {
      const d = new URLSearchParams({
        likelihood: $('[data-field="likelihood"]', tr).textContent.trim(), impact: $('[data-field="impact"]', tr).textContent.trim(),
        status: $("[data-status-select]", tr).value, ...change,
      });
      try {
        const r = await post(tr.dataset.update, d); const j = await r.json();
        if (!j.ok) { toast(j.error || "Could not update", "error"); return; }
        $('[data-field="likelihood"]', tr).textContent = j.likelihood; $('[data-field="impact"]', tr).textContent = j.impact;
        $(".score-num", tr).textContent = j.score; const chip = $(".sev-chip", tr); chip.className = "chip sev-chip " + j.severity; chip.textContent = j.severity;
        const res = $(".resid-num", tr); if (res) res.textContent = j.residual;
        const why = document.getElementById("why-" + j.code); if (why) { const rr = $(".resid-num-why", why); if (rr) rr.textContent = j.residual; }
        toast(j.code + " updated: score " + j.score + " (" + j.severity + ")", "success");
      } catch (err) { toast("Network error: change not saved", "error"); }
    }
  }
  const addDlg = $("#add-risk-dialog");
  if (addDlg) { $$("[data-open-add]").forEach((b) => b.addEventListener("click", () => addDlg.showModal())); $$("[data-close-dlg]").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close())); }

  /* ------------------------------------------------------------------ heatmap */
  const hm = $("#hm");
  if (hm) {
    const body = $("#panel-body"), empty = $("#panel-empty"), reg = hm.dataset.register;
    $$(".hm-cell", hm).forEach((cell) => cell.addEventListener("click", () => {
      $$(".hm-cell.sel", hm).forEach((c) => c.classList.remove("sel")); cell.classList.add("sel");
      empty.classList.add("hide"); const l = cell.dataset.l, i = cell.dataset.i, risks = $$(".rk", cell);
      body.innerHTML = '<p style="margin-bottom:10px"><b>L' + l + " × I" + i + '</b> · score ' + l * i + ' <span class="chip ' + cell.dataset.sev + '">' + cell.dataset.sev + "</span> · " + risks.length + " risk" + (risks.length === 1 ? "" : "s") + "</p>" +
        risks.map((r) => '<div class="panel-risk"><span class="chip code">' + esc(r.dataset.code) + "</span> <b>" + esc(r.dataset.title) + '</b><div class="muted small">' + esc(r.dataset.status) + " · " + esc(r.dataset.cat) + "</div></div>").join("") +
        (risks.length ? '<a class="btn btn-sm" style="margin-top:12px" href="' + reg + "?cell=L" + l + "I" + i + '">View in register</a>' : '<p class="muted small">No risks in this cell.</p>');
    }));
  }

  /* ------------------------------------------------------------------ mitigation board: drag and drop */
  const board = $("#board");
  if (board) {
    let drag = null;
    const refresh = (j) => {
      const set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
      set("n-total", j.total); set("n-resid", j.residual); set("n-done", j.done); set("n-items", j.n_items);
      const w = (id, p) => { const el = $("#" + id + " > span"); if (el) el.style.width = p + "%"; };
      w("bar-total", j.pct_total); w("bar-resid", j.pct_residual); w("bar-done", j.pct_done);
      $$(".col", board).forEach((c) => { const n = $(".count", c); if (n) n.textContent = $$(".task", c).length; });
      $$(".empty-col", board).forEach((e) => e.classList.toggle("hide", !!$(".task", e.parentElement)));
    };
    $$(".task", board).forEach((t) => {
      t.addEventListener("dragstart", (e) => { drag = t; t.classList.add("dragging"); e.dataTransfer.effectAllowed = "move"; try { e.dataTransfer.setData("text/plain", t.dataset.id); } catch (x) {} });
      t.addEventListener("dragend", () => { t.classList.remove("dragging"); $$(".col.over").forEach((c) => c.classList.remove("over")); drag = null; });
    });
    $$(".col", board).forEach((col) => {
      col.addEventListener("dragover", (e) => { if (drag) { e.preventDefault(); col.classList.add("over"); } });
      col.addEventListener("dragleave", (e) => { if (!col.contains(e.relatedTarget)) col.classList.remove("over"); });
      col.addEventListener("drop", async (e) => {
        e.preventDefault(); col.classList.remove("over"); if (!drag) return;
        const t = drag, from = t.parentElement, status = col.dataset.status;
        if (from === col) return; col.appendChild(t);
        try {
          const r = await post(t.dataset.url, { status }); const j = await r.json();
          if (!j.ok) throw new Error(); const sel = $("select[name=status]", t); if (sel) sel.value = status;
          refresh(j); toast("Moved to " + j.label, "success");
        } catch (err) { from.appendChild(t); refresh({}); toast("Could not move the task", "error"); }
      });
    });
    $$("select[name=status]", board).forEach((sel) => sel.addEventListener("change", async () => {
      const t = sel.closest(".task"), col = $('.col[data-status="' + sel.value + '"]', board);
      try {
        const r = await post(t.dataset.url, { status: sel.value }); const j = await r.json(); if (!j.ok) throw new Error();
        col.appendChild(t); refresh(j); toast("Moved to " + j.label, "success");
      } catch (e) { toast("Could not update the task", "error"); }
    }));
  }

  /* ------------------------------------------------------------------ run progress */
  const prog = $("#run-progress");
  if (prog) {
    const url = prog.dataset.status, next = prog.dataset.next, retry = prog.dataset.retry;
    const list = $("#stage-list"), bar = $("#run-bar > span"), pct = $("#run-pct"), title = $("#run-title"), sub = $("#run-sub");
    const ICON = { done: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>', active: '<span class="spinner"></span>', waiting: '<svg width="8" height="8"><circle cx="4" cy="4" r="3" fill="currentColor"/></svg>' };
    let revealed = 0, last = null, finished = false;
    const render = () => {
      if (!last) return;
      const stages = last.stages, target = stages.filter((s) => s.state === "done").length;
      list.innerHTML = stages.map((s, n) => {
        const st = n < revealed ? "done" : n === revealed && last.status === "running" ? "active" : n === revealed && revealed < target ? "active" : "waiting";
        return '<div class="run-stage ' + st + '"><span class="st">' + ICON[st] + "</span><div><b>" + esc(s.label) + "</b><small>" + esc(s.blurb) + "</small></div></div>";
      }).join("");
      const p = Math.round((100 * revealed) / stages.length); bar.style.width = p + "%"; pct.textContent = p + "%";
    };
    const tick = setInterval(() => {   // reveal one finished stage at a time so fast offline runs are still readable
      if (!last) return; const target = last.stages.filter((s) => s.state === "done").length;
      if (revealed < target) { revealed++; render(); }
      else if (last.status === "complete" && !finished) { finished = true; clearInterval(tick); title.textContent = "Analysis complete"; sub.textContent = last.risk_count + " risks found. Opening the failure story…"; setTimeout(() => (location.href = next), 700); }
    }, 380);
    const poll = async () => {
      try {
        last = await (await fetch(url, { credentials: "same-origin" })).json(); render();
        if (last.status === "failed") {
          clearInterval(tick); title.textContent = "The analysis could not be completed";
          sub.innerHTML = esc(last.error || "Something went wrong.") + ' Your plan is unchanged. <a href="' + retry + '">Back to the plan</a>'; $("#run-bar").classList.add("hide"); return;
        }
        if (last.status === "running" || !finished) setTimeout(poll, 900);
      } catch (e) { setTimeout(poll, 2000); }
    };
    poll();
  }

  /* ------------------------------------------------------------------ health chart tooltips + clickable rows */
  const tip = $("#chart-tip");
  if (tip) {
    $$("[data-tip]").forEach((p) => {
      p.addEventListener("mousemove", (e) => { const box = tip.parentElement.getBoundingClientRect(); tip.style.display = "block"; tip.innerHTML = p.dataset.tip; tip.style.left = e.clientX - box.left + "px"; tip.style.top = e.clientY - box.top + "px"; });
      p.addEventListener("mouseleave", () => (tip.style.display = "none"));
    });
  }
  $$("tr.click[data-href]").forEach((r) => r.addEventListener("click", (e) => { if (!e.target.closest("a,button")) location.href = r.dataset.href; }));

  /* ------------------------------------------------------------------ swipe between plan tabs (phones) */
  (function () {
    const tabs = $$(".tabs a"); if (tabs.length < 2) return;
    const cur = tabs.findIndex((a) => a.classList.contains("on")); if (cur < 0) return;
    const main = $("#content"); if (!main) return;
    let x0 = 0, y0 = 0, t0 = 0, ok = false;
    main.addEventListener("touchstart", (e) => {
      const t = e.touches[0]; x0 = t.clientX; y0 = t.clientY; t0 = Date.now();
      ok = e.touches.length === 1 && !e.target.closest(".table-wrap, input, select, textarea, .tabs, .col, .hm-cell, dialog, [draggable]");
    }, { passive: true });
    main.addEventListener("touchend", (e) => {
      if (!ok) return; ok = false;
      const t = e.changedTouches[0], dx = t.clientX - x0, dy = t.clientY - y0;
      if (Math.abs(dx) < 70 || Math.abs(dx) < Math.abs(dy) * 1.6 || Date.now() - t0 > 700) return;
      const next = tabs[cur + (dx < 0 ? 1 : -1)]; if (!next) return;
      main.classList.add("swipe-hint-active"); main.style.opacity = "0"; main.style.transform = "translateX(" + (dx < 0 ? "-" : "") + "24px)";
      setTimeout(() => { location.href = next.href; }, 140);
    }, { passive: true });
  })();
})();
