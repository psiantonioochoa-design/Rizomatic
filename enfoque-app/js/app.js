/* ===== Enfoque — lógica de la app ===== */
(() => {
  "use strict";

  const STORAGE_KEY = "enfoque.v1";
  const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
  const todayStr = () => new Date().toISOString().slice(0, 10);

  // ---------- estado por defecto ----------
  function defaultState() {
    return {
      tasks: [],      // {id,title,priority,when,estimate,subtasks:[],done,doneAt,createdAt,focused}
      habits: [],     // {id,name,streak,lastDone,history:[]}
      settings: { sound: true, vibrate: true, dark: true },
      stats: { doneTotal: 0, sessionsTotal: 0, streakDays: 0, lastActiveDate: null },
      timer: { sessionsToday: 0, focusMinutesToday: 0, lastDate: todayStr() },
      focusTaskId: null,
    };
  }

  function loadState() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return defaultState();
      const parsed = JSON.parse(raw);
      return Object.assign(defaultState(), parsed);
    } catch (e) {
      return defaultState();
    }
  }

  let state = loadState();

  function save() {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  }

  // reset per-day counters + streak bookkeeping
  (function rollDay() {
    const t = todayStr();
    if (state.timer.lastDate !== t) {
      state.timer.sessionsToday = 0;
      state.timer.focusMinutesToday = 0;
      state.timer.lastDate = t;
    }
    if (state.stats.lastActiveDate !== t) {
      const yesterday = new Date(Date.now() - 86400000).toISOString().slice(0, 10);
      if (state.stats.lastActiveDate === yesterday) {
        state.stats.streakDays += 1;
      } else if (state.stats.lastActiveDate !== null) {
        state.stats.streakDays = 1;
      } else {
        state.stats.streakDays = 1;
      }
      state.stats.lastActiveDate = t;
      save();
    }
  })();

  // ---------- utilidades UI ----------
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  let toastTimer = null;
  function toast(msg) {
    const el = $("#toast");
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, 1600);
  }

  function vibrate(ms) {
    if (state.settings.vibrate && navigator.vibrate) {
      try { navigator.vibrate(ms); } catch (e) {}
    }
  }

  let audioCtx = null;
  function playChime() {
    if (!state.settings.sound) return;
    try {
      audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
      const o = audioCtx.createOscillator();
      const g = audioCtx.createGain();
      o.type = "sine";
      o.frequency.value = 880;
      g.gain.value = 0.001;
      o.connect(g); g.connect(audioCtx.destination);
      const now = audioCtx.currentTime;
      g.gain.exponentialRampToValueAtTime(0.15, now + 0.02);
      g.gain.exponentialRampToValueAtTime(0.001, now + 0.5);
      o.start(now);
      o.stop(now + 0.55);
    } catch (e) {}
  }

  // ---------- navegación por pestañas ----------
  function showView(name) {
    $$(".view").forEach(v => v.classList.remove("active"));
    $(`#view-${name}`).classList.add("active");
    $$(".nav-btn").forEach(b => b.classList.toggle("active", b.dataset.view === name));
    $("#views").scrollTop = 0;
  }
  $$(".nav-btn").forEach(btn => {
    btn.addEventListener("click", () => showView(btn.dataset.view));
  });

  // ---------- saludo y fecha ----------
  function renderHeader() {
    const h = new Date().getHours();
    const g = h < 12 ? "Buenos días" : h < 20 ? "Buenas tardes" : "Buenas noches";
    $("#greeting").textContent = g;
    $("#today-date").textContent = new Date().toLocaleDateString("es-ES", {
      weekday: "long", day: "numeric", month: "long",
    });
  }

  // ---------- render de tareas ----------
  function taskTagLabel(t) {
    const tags = [];
    if (t.estimate) tags.push(`⏱ ${t.estimate} min`);
    if (t.subtasks && t.subtasks.length) {
      const done = t.subtasks.filter(s => s.done).length;
      tags.push(`✅ ${done}/${t.subtasks.length}`);
    }
    if (t.when === "manana") tags.push("Mañana");
    if (t.when === "algun_dia") tags.push("Algún día");
    return tags;
  }

  function taskItemHTML(t) {
    const prio = t.priority || "media";
    const focused = state.focusTaskId === t.id;
    const tags = taskTagLabel(t);
    return `
      <li class="task-item prio-${prio} ${t.done ? "done" : ""}" data-id="${t.id}">
        <button class="task-check" data-action="toggle">${t.done ? "✓" : ""}</button>
        <div class="task-body" data-action="edit">
          <div class="task-title">${escapeHtml(t.title)}</div>
          ${tags.length ? `<div class="task-meta">${tags.map(x => `<span class="task-tag">${x}</span>`).join("")}</div>` : ""}
        </div>
        <button class="task-focus-btn ${focused ? "is-focused" : ""}" data-action="focus" aria-label="Enfocar">${focused ? "🎯" : "🎯"}</button>
      </li>`;
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function renderTasks() {
    const active = state.tasks.filter(t => !t.done);
    const today = active.filter(t => t.when === "hoy" || !t.when);
    const inbox = active.filter(t => t.when === "algun_dia");
    const doneToday = state.tasks.filter(t => t.done && t.when !== undefined && (t.when === "hoy" || !t.when));

    $("#today-count").textContent = today.length;
    $("#inbox-count").textContent = inbox.length;

    const doneCountToday = state.tasks.filter(t => t.done && (t.when === "hoy" || !t.when)).length;
    const totalToday = today.length + doneCountToday;
    const pct = totalToday ? Math.round((doneCountToday / totalToday) * 100) : 0;
    $("#today-progress-bar").style.width = pct + "%";

    $("#today-list").innerHTML = today
      .sort(sortByPriority)
      .map(taskItemHTML)
      .join("") + state.tasks.filter(t => t.done && (t.when === "hoy" || !t.when))
      .map(taskItemHTML).join("");

    $("#inbox-list").innerHTML = inbox.sort(sortByPriority).map(taskItemHTML).join("");

    $("#empty-state").hidden = state.tasks.length !== 0;

    renderProjectChips();
    renderAllList();
    renderFocusCard();
  }

  function sortByPriority(a, b) {
    const order = { alta: 0, media: 1, baja: 2 };
    return (order[a.priority] ?? 1) - (order[b.priority] ?? 1);
  }

  let currentFilter = "todas";
  function renderProjectChips() {
    const chips = [
      { id: "todas", label: "Todas" },
      { id: "hoy", label: "Hoy" },
      { id: "manana", label: "Mañana" },
      { id: "algun_dia", label: "Algún día" },
      { id: "done", label: "Completadas" },
    ];
    $("#project-chips").innerHTML = chips.map(c =>
      `<button class="chip ${currentFilter === c.id ? "active" : ""}" data-filter="${c.id}">${c.label}</button>`
    ).join("");
    $$("#project-chips .chip").forEach(chip => {
      chip.addEventListener("click", () => {
        currentFilter = chip.dataset.filter;
        renderAllList();
        renderProjectChips();
      });
    });
  }

  function renderAllList() {
    let list = state.tasks.slice();
    if (currentFilter === "hoy") list = list.filter(t => (t.when === "hoy" || !t.when) && !t.done);
    else if (currentFilter === "manana") list = list.filter(t => t.when === "manana" && !t.done);
    else if (currentFilter === "algun_dia") list = list.filter(t => t.when === "algun_dia" && !t.done);
    else if (currentFilter === "done") list = list.filter(t => t.done);
    else list = list.filter(t => !t.done);

    list.sort(sortByPriority);
    $("#all-list").innerHTML = list.length
      ? list.map(taskItemHTML).join("")
      : `<div class="empty-state"><div class="empty-emoji">🗒️</div><p>Nada por aquí.</p></div>`;
  }

  function renderFocusCard() {
    const t = state.tasks.find(x => x.id === state.focusTaskId && !x.done);
    if (!t) {
      state.focusTaskId = null;
      $("#focus-empty").hidden = false;
      $("#focus-active").hidden = true;
      $("#timer-task-label").textContent = "Sin tarea seleccionada";
      return;
    }
    $("#focus-empty").hidden = true;
    $("#focus-active").hidden = false;
    $("#focus-task-title").textContent = t.title;
    $("#timer-task-label").textContent = "Enfocado en: " + t.title;
  }

  // ---------- interacción de listas (delegación) ----------
  function handleListClick(e) {
    const li = e.target.closest(".task-item");
    if (!li) return;
    const id = li.dataset.id;
    const task = state.tasks.find(t => t.id === id);
    if (!task) return;
    const action = e.target.closest("[data-action]")?.dataset.action;

    if (action === "toggle") {
      task.done = !task.done;
      if (task.done) {
        task.doneAt = Date.now();
        state.stats.doneTotal += 1;
        vibrate(15);
        playChime();
        toast("¡Bien hecho! ✅");
        if (state.focusTaskId === task.id) state.focusTaskId = null;
      } else {
        state.stats.doneTotal = Math.max(0, state.stats.doneTotal - 1);
      }
      save();
      renderTasks();
      renderStats();
    } else if (action === "focus") {
      state.focusTaskId = state.focusTaskId === task.id ? null : task.id;
      save();
      renderTasks();
    } else if (action === "edit") {
      openSheet(task);
    }
  }
  $("#today-list").addEventListener("click", handleListClick);
  $("#inbox-list").addEventListener("click", handleListClick);
  $("#all-list").addEventListener("click", handleListClick);

  // ---------- quick add ----------
  function addTask(title, when = "hoy") {
    title = title.trim();
    if (!title) return;
    state.tasks.unshift({
      id: uid(), title, priority: "media", when,
      estimate: null, subtasks: [], done: false, createdAt: Date.now(),
    });
    save();
    renderTasks();
  }
  $("#quickadd-btn").addEventListener("click", () => {
    addTask($("#quickadd-input").value, "hoy");
    $("#quickadd-input").value = "";
    $("#quickadd-input").focus();
  });
  $("#quickadd-input").addEventListener("keydown", e => {
    if (e.key === "Enter") {
      addTask($("#quickadd-input").value, "hoy");
      $("#quickadd-input").value = "";
    }
  });

  $("#add-project-btn").addEventListener("click", () => {
    const title = prompt("Añadir una tarea para 'Algún día':");
    if (title) addTask(title, "algun_dia");
  });

  // ---------- focus card buttons ----------
  $("#focus-done").addEventListener("click", () => {
    const t = state.tasks.find(x => x.id === state.focusTaskId);
    if (t) {
      t.done = true;
      t.doneAt = Date.now();
      state.stats.doneTotal += 1;
      state.focusTaskId = null;
      vibrate(15); playChime(); toast("¡Bien hecho! ✅");
      save(); renderTasks(); renderStats();
    }
  });
  $("#focus-clear").addEventListener("click", () => {
    state.focusTaskId = null;
    save(); renderTasks();
  });
  $("#focus-start-timer").addEventListener("click", () => {
    showView("enfoque");
    if (!timerRunning) startTimer();
  });

  // ---------- sheet de edición de tarea ----------
  let editingTaskId = null;
  function openSheet(task) {
    editingTaskId = task.id;
    $("#sheet-title").value = task.title;
    setPicker("#sheet-priority", ".prio-btn", "p", task.priority || "media");
    setPicker("#sheet-when", "button", "w", task.when || "hoy");
    setPicker("#sheet-estimate", "button", "e", task.estimate ? String(task.estimate) : null);
    renderSubtasks(task);
    $("#sheet-backdrop").hidden = false;
    $("#task-sheet").hidden = false;
  }
  function closeSheet() {
    $("#sheet-backdrop").hidden = true;
    $("#task-sheet").hidden = true;
    editingTaskId = null;
  }
  function setPicker(containerSel, itemSel, dataAttr, value) {
    $$(containerSel + " " + itemSel).forEach(b => {
      b.classList.toggle("selected", b.dataset[dataAttr] === value);
    });
  }
  $("#sheet-priority").addEventListener("click", e => {
    const b = e.target.closest(".prio-btn"); if (!b) return;
    setPicker("#sheet-priority", ".prio-btn", "p", b.dataset.p);
  });
  $("#sheet-when").addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b) return;
    setPicker("#sheet-when", "button", "w", b.dataset.w);
  });
  $("#sheet-estimate").addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b) return;
    const isSame = b.classList.contains("selected");
    setPicker("#sheet-estimate", "button", "e", isSame ? null : b.dataset.e);
  });

  function renderSubtasks(task) {
    $("#sheet-subtasks").innerHTML = (task.subtasks || []).map(s => `
      <li class="subtask-item ${s.done ? "done" : ""}" data-sid="${s.id}">
        <button class="subtask-check ${s.done ? "done" : ""}" data-saction="toggle">${s.done ? "✓" : ""}</button>
        <span class="subtask-text">${escapeHtml(s.text)}</span>
        <button class="subtask-remove" data-saction="remove">✕</button>
      </li>`).join("");
  }
  $("#sheet-subtasks").addEventListener("click", e => {
    const li = e.target.closest(".subtask-item"); if (!li) return;
    const task = state.tasks.find(t => t.id === editingTaskId);
    if (!task) return;
    const sub = task.subtasks.find(s => s.id === li.dataset.sid);
    const action = e.target.closest("[data-saction]")?.dataset.saction;
    if (action === "toggle") sub.done = !sub.done;
    else if (action === "remove") task.subtasks = task.subtasks.filter(s => s.id !== sub.id);
    renderSubtasks(task);
  });
  $("#sheet-subtask-add-btn").addEventListener("click", addSubtaskFromInput);
  $("#sheet-subtask-input").addEventListener("keydown", e => { if (e.key === "Enter") addSubtaskFromInput(); });
  function addSubtaskFromInput() {
    const input = $("#sheet-subtask-input");
    const text = input.value.trim();
    if (!text) return;
    const task = state.tasks.find(t => t.id === editingTaskId);
    if (!task) return;
    task.subtasks = task.subtasks || [];
    task.subtasks.push({ id: uid(), text, done: false });
    input.value = "";
    renderSubtasks(task);
  }

  $("#sheet-save").addEventListener("click", () => {
    const task = state.tasks.find(t => t.id === editingTaskId);
    if (!task) return;
    task.title = $("#sheet-title").value.trim() || task.title;
    task.priority = $("#sheet-priority .prio-btn.selected")?.dataset.p || "media";
    task.when = $("#sheet-when button.selected")?.dataset.w || "hoy";
    const est = $("#sheet-estimate button.selected")?.dataset.e;
    task.estimate = est ? Number(est) : null;
    save();
    renderTasks();
    closeSheet();
    toast("Guardado");
  });
  $("#sheet-delete").addEventListener("click", () => {
    if (!editingTaskId) return;
    state.tasks = state.tasks.filter(t => t.id !== editingTaskId);
    if (state.focusTaskId === editingTaskId) state.focusTaskId = null;
    save();
    renderTasks();
    closeSheet();
  });
  $("#sheet-backdrop").addEventListener("click", closeSheet);

  // ---------- temporizador Pomodoro ----------
  let timerRunning = false;
  let timerMinutes = 25;
  let timerSecondsLeft = 25 * 60;
  let timerTotalSeconds = 25 * 60;
  let timerInterval = null;
  const CIRC = 2 * Math.PI * 90;
  $("#timer-progress").style.strokeDasharray = String(CIRC);

  function updateTimerDisplay() {
    const m = Math.floor(timerSecondsLeft / 60).toString().padStart(2, "0");
    const s = Math.floor(timerSecondsLeft % 60).toString().padStart(2, "0");
    $("#timer-display").textContent = `${m}:${s}`;
    const frac = 1 - timerSecondsLeft / timerTotalSeconds;
    $("#timer-progress").style.strokeDashoffset = String(CIRC * frac);
  }

  function startTimer() {
    timerRunning = true;
    $("#timer-toggle").textContent = "⏸️ Pausar";
    timerInterval = setInterval(() => {
      timerSecondsLeft -= 1;
      if (timerSecondsLeft <= 0) {
        completeTimerSession();
        return;
      }
      updateTimerDisplay();
    }, 1000);
  }
  function pauseTimer() {
    timerRunning = false;
    $("#timer-toggle").textContent = "▶️ Continuar";
    clearInterval(timerInterval);
  }
  function resetTimer() {
    pauseTimer();
    timerSecondsLeft = timerTotalSeconds;
    $("#timer-toggle").textContent = "▶️ Empezar";
    updateTimerDisplay();
  }
  function completeTimerSession() {
    clearInterval(timerInterval);
    timerRunning = false;
    $("#timer-toggle").textContent = "▶️ Empezar";
    timerSecondsLeft = 0;
    updateTimerDisplay();
    vibrate([100, 60, 100]);
    playChime();
    if (timerMinutes >= 15) {
      state.timer.sessionsToday += 1;
      state.stats.sessionsTotal += 1;
    }
    state.timer.focusMinutesToday += timerMinutes;
    save();
    renderTimerStats();
    toast(timerMinutes >= 15 ? "Sesión de enfoque completada 🎉" : "Descanso terminado");
    setTimeout(resetTimer, 1200);
  }

  $("#timer-toggle").addEventListener("click", () => {
    if (timerRunning) pauseTimer(); else startTimer();
  });
  $("#timer-reset").addEventListener("click", resetTimer);
  $$(".mode-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      $$(".mode-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      timerMinutes = Number(btn.dataset.min);
      timerTotalSeconds = timerMinutes * 60;
      resetTimer();
    });
  });

  function renderTimerStats() {
    $("#sessions-today").textContent = state.timer.sessionsToday;
    $("#focus-minutes-today").textContent = state.timer.focusMinutesToday;
  }

  // ---------- hábitos ----------
  function habitItemHTML(h) {
    const doneToday = h.lastDone === todayStr();
    return `
      <li class="habit-item" data-id="${h.id}">
        <button class="habit-check ${doneToday ? "done" : ""}" data-haction="toggle">${doneToday ? "✓" : ""}</button>
        <div class="habit-name">${escapeHtml(h.name)}</div>
        <div class="habit-streak">🔥 ${h.streak || 0}</div>
        <button class="habit-delete" data-haction="delete">✕</button>
      </li>`;
  }
  function renderHabits() {
    $("#habit-list").innerHTML = state.habits.length
      ? state.habits.map(habitItemHTML).join("")
      : `<div class="empty-state"><div class="empty-emoji">🔁</div><p>Añade un hábito para empezar tu racha.</p></div>`;
  }
  $("#habit-list").addEventListener("click", e => {
    const li = e.target.closest(".habit-item"); if (!li) return;
    const h = state.habits.find(x => x.id === li.dataset.id);
    if (!h) return;
    const action = e.target.closest("[data-haction]")?.dataset.haction;
    const t = todayStr();
    if (action === "toggle") {
      if (h.lastDone === t) {
        h.lastDone = null;
        h.streak = Math.max(0, (h.streak || 1) - 1);
      } else {
        const yesterday = new Date(Date.now() - 86400000).toISOString().slice(0, 10);
        h.streak = h.lastDone === yesterday ? (h.streak || 0) + 1 : 1;
        h.lastDone = t;
        vibrate(15); playChime();
      }
      save(); renderHabits();
    } else if (action === "delete") {
      if (confirm(`¿Eliminar "${h.name}"?`)) {
        state.habits = state.habits.filter(x => x.id !== h.id);
        save(); renderHabits();
      }
    }
  });
  $("#habit-add-btn").addEventListener("click", addHabitFromInput);
  $("#habit-input").addEventListener("keydown", e => { if (e.key === "Enter") addHabitFromInput(); });
  function addHabitFromInput() {
    const input = $("#habit-input");
    const name = input.value.trim();
    if (!name) return;
    state.habits.push({ id: uid(), name, streak: 0, lastDone: null });
    input.value = "";
    save(); renderHabits();
  }

  // ---------- estadísticas / ajustes ----------
  function renderStats() {
    $("#stat-streak").textContent = state.stats.streakDays;
    $("#stat-done-total").textContent = state.stats.doneTotal;
    $("#stat-sessions-total").textContent = state.stats.sessionsTotal;
  }

  function applySettingsToUI() {
    $("#setting-sound").checked = state.settings.sound;
    $("#setting-vibrate").checked = state.settings.vibrate;
    $("#setting-dark").checked = state.settings.dark;
    document.body.classList.toggle("light-mode", !state.settings.dark);
  }
  $("#setting-sound").addEventListener("change", e => { state.settings.sound = e.target.checked; save(); });
  $("#setting-vibrate").addEventListener("change", e => { state.settings.vibrate = e.target.checked; save(); });
  $("#setting-dark").addEventListener("change", e => {
    state.settings.dark = e.target.checked;
    document.body.classList.toggle("light-mode", !state.settings.dark);
    save();
  });

  $("#settings-btn").addEventListener("click", () => showView("yo"));

  // ---------- exportar / importar / borrar ----------
  $("#export-btn").addEventListener("click", () => {
    const blob = new Blob([JSON.stringify(state, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `enfoque-backup-${todayStr()}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    toast("Copia exportada");
  });
  $("#import-btn").addEventListener("click", () => $("#import-file").click());
  $("#import-file").addEventListener("change", e => {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const parsed = JSON.parse(reader.result);
        state = Object.assign(defaultState(), parsed);
        save();
        renderAll();
        toast("Copia importada");
      } catch (err) {
        alert("No se pudo leer el archivo.");
      }
    };
    reader.readAsText(file);
    e.target.value = "";
  });
  $("#reset-btn").addEventListener("click", () => {
    if (confirm("Esto borrará todas tus tareas, hábitos y estadísticas. ¿Continuar?")) {
      state = defaultState();
      save();
      renderAll();
      toast("Datos borrados");
    }
  });

  // ---------- render general ----------
  function renderAll() {
    renderHeader();
    renderTasks();
    renderHabits();
    renderStats();
    renderTimerStats();
    applySettingsToUI();
    updateTimerDisplay();
  }
  renderAll();

  // ---------- service worker ----------
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("sw.js").catch(() => {});
    });
  }
})();
