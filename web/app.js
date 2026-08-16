const $ = (id) => document.getElementById(id);

let gameId = null;
let busy = false;
let autoTimer = null;
let replay = null;
let replayIndex = 0;
let replayAuto = null;

const VIS = { public: "", wolf: "狼人视角", wolf_team: "狼队", hidden: "隐藏", secret: "绝密" };

const ICONS = {
  play: '<svg viewBox="0 0 24 24" aria-hidden="true"><polygon points="6 3 20 12 6 21 6 3" fill="currentColor" stroke="none"/></svg>',
  pause: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="4" width="4" height="16" rx="1" fill="currentColor"/><rect x="14" y="4" width="4" height="16" rx="1" fill="currentColor"/></svg>',
  moon: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  sun: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>',
  crown: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m2 4 3 12h14l3-12-6 7-4-7-4 7-6-7z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M5 20h14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>',
  target: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="1.8"/><circle cx="12" cy="12" r="5" fill="none" stroke="currentColor" stroke-width="1.8"/><circle cx="12" cy="12" r="1" fill="currentColor"/></svg>',
  vote: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="3" width="16" height="18" rx="2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="m8.5 12 2.5 2.5 4.5-5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  flag: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><line x1="4" y1="22" x2="4" y2="15" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>',
  bell: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3a7 7 0 0 0-7 7c0 4.5-1.8 6-1.8 6h17.6s-1.8-1.5-1.8-6a7 7 0 0 0-7-7z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M10 19.5h4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>',
  chat: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  list: '<svg viewBox="0 0 24 24" aria-hidden="true"><line x1="8" y1="6" x2="21" y2="6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><line x1="8" y1="12" x2="21" y2="12" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><line x1="8" y1="18" x2="21" y2="18" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><line x1="3" y1="6" x2="3.01" y2="6" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/><line x1="3" y1="12" x2="3.01" y2="12" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/><line x1="3" y1="18" x2="3.01" y2="18" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>',
};

const CENTER_ICON = '<svg class="center-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';

async function api(path, options) {
  const resp = await fetch(path, options);
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.error || resp.statusText);
  return data;
}

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function setBusy(value) {
  busy = value;
  $("btnStep").disabled = value || (!gameId && !replay);
  $("btnAuto").disabled = value || (!gameId && !replay);
}

function setLive(state) {
  const chip = $("liveChip");
  chip.classList.remove("busy", "over", "replay");
  if (state) chip.classList.add(state);
  $("liveText").textContent =
    state === "busy" ? "模拟中" : state === "over" ? "已结束" : state === "replay" ? "回放" : "就绪";
}

function phaseIconHtml(phase) {
  if (phase.startsWith("night")) return ICONS.moon;
  if (phase.includes("sheriff")) return ICONS.crown;
  if (phase === "day_judge_wwk") return ICONS.bell;
  if (phase === "shoot") return ICONS.target;
  if (phase === "day_vote") return ICONS.vote;
  if (phase === "game_over") return ICONS.flag;
  return ICONS.sun;
}

function boardInfo(board) {
  if (board === "fog_bell_12") return { title: "雾隐钟鸣", sub: "12 人局 · 钟鸣" };
  return { title: "狼王守卫局", sub: "12 人局" };
}

function centerHtml(board) {
  const info = boardInfo(board);
  return `
    <div class="table-center">
      ${CENTER_ICON}
      <span class="center-title">${info.title}</span>
      <span class="center-sub">${info.sub}</span>
    </div>`;
}

function init() {
  $("mode").addEventListener("change", () => {
    $("model").disabled = $("mode").value !== "llm";
  });
  $("phaseIcon").innerHTML = ICONS.moon;
  $("btnStart").addEventListener("click", startGame);
  $("btnStep").addEventListener("click", onStep);
  $("btnAuto").addEventListener("click", toggleAuto);
  $("btnReset").addEventListener("click", reset);
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((x) => x.classList.remove("active"));
      document.querySelectorAll(".feed").forEach((x) => x.classList.remove("active"));
      btn.classList.add("active");
      $(btn.dataset.tab).classList.add("active");
    });
  });
  fetchConfig();
  renderRuns();
}

async function fetchConfig() {
  try {
    const cfg = await api("/api/config");
    $("model").value = cfg.model || "";
    const boardSel = $("board");
    boardSel.innerHTML = "";
    (cfg.boards || ["wolf_king_12"]).forEach((b) => {
      const opt = document.createElement("option");
      opt.value = b;
      opt.textContent = b === "fog_bell_12" ? "雾隐钟鸣" : "狼王守卫";
      boardSel.appendChild(opt);
    });
    boardSel.value = cfg.default_board || "wolf_king_12";
  } catch (e) {
    /* server may still be starting */
  }
}

async function startGame() {
  stopAuto();
  replay = null;
  gameId = null;
  setBusy(true);
  setLive("busy");
  try {
    const body = {
      mode: $("mode").value,
      board: $("board").value,
      model: $("model").value.trim() || undefined,
    };
    const data = await api("/api/game", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    gameId = data.game_id;
    renderState(data.state);
  } catch (e) {
    alert(e.message);
    setLive();
  } finally {
    setBusy(false);
  }
}

async function onStep() {
  if (replay) {
    replayStep();
    return;
  }
  if (!gameId || busy) return;
  setBusy(true);
  setLive("busy");
  try {
    const data = await api(`/api/game/${gameId}/step`, { method: "POST" });
    renderState(data);
    if (data.over) {
      stopAuto();
      setLive("over");
      renderRuns();
    }
  } catch (e) {
    alert(e.message);
    setLive();
  } finally {
    setBusy(false);
  }
}

function toggleAuto() {
  if (replay) {
    if (replayAuto) {
      clearInterval(replayAuto);
      replayAuto = null;
      setAutoButton(false);
    } else {
      replayAuto = setInterval(replayStep, 500);
      setAutoButton(true);
    }
    return;
  }
  if (autoTimer) {
    stopAuto();
    return;
  }
  autoTimer = setInterval(onStep, 650);
  setAutoButton(true);
}

function stopAuto() {
  if (autoTimer) clearInterval(autoTimer);
  autoTimer = null;
  setAutoButton(false);
}

function setAutoButton(active) {
  $("autoText").textContent = active ? "暂停" : "自动";
  $("autoIcon").innerHTML = active ? ICONS.pause : ICONS.play;
}

function reset() {
  stopAuto();
  if (replayAuto) clearInterval(replayAuto);
  replayAuto = null;
  gameId = null;
  replay = null;
  replayIndex = 0;
  $("table").innerHTML = centerHtml($("board").value);
  $("statusStrip").textContent = "尚未开始";
  $("phaseLabel").textContent = "等待开局";
  $("phaseMeta").textContent = "--";
  $("phaseIcon").innerHTML = ICONS.moon;
  $("phaseIcon").className = "phase-icon";
  $("chipRound").textContent = "轮次 --";
  $("chipSheriff").textContent = "警长 --";
  $("chipBell").textContent = "钟鸣 --";
  $("chipPhase").textContent = "等待开局";
  $("chipPhase").className = "phase-chip";
  $("winnerBanner").classList.add("hidden");
  $("events").innerHTML = emptyNote("暂无事件", ICONS.list);
  $("speech").innerHTML = emptyNote("暂无发言", ICONS.chat);
  setLive();
  setBusy(false);
}

function renderState(state) {
  renderSeats(state.players, state.board);
  renderPhase(state);
  renderEvents(state.events);
  renderSpeeches(state.speeches);
  const causeLabel = { bell: "钟胜", extermination: "阵营清剿", rounds: "轮数上限" };
  $("statusStrip").textContent = state.over
    ? `胜方：${state.winner} · 共 ${state.round} 轮${state.winner_cause ? " · " + (causeLabel[state.winner_cause] || state.winner_cause) : ""}`
    : `第 ${state.round} 轮 · ${state.phase_label}`;
  $("chipRound").textContent = `轮次 ${state.round}`;
  $("chipSheriff").textContent = `警长 ${state.sheriff_id ? state.sheriff_id + "号" : "无"}`;
  $("chipBell").textContent =
    state.board === "fog_bell_12"
      ? state.over || state.bell_public
        ? `钟鸣 ${state.bell}`
        : "钟鸣 ??"
      : "钟鸣 --";
  $("chipPhase").textContent = state.phase_label;
  $("chipPhase").className = "phase-chip" + (state.over ? " over" : state.phase.startsWith("night") ? " night" : "");
}

function renderSeats(players, board) {
  const table = $("table");
  table.innerHTML = centerHtml(board);
  const n = players.length;
  players.forEach((p, i) => {
    const seat = el("div", "seat");
    seat.classList.add(p.camp === "狼人阵营" ? "wolf" : "good");
    if (!p.alive) seat.classList.add("dead");
    if (p.sheriff) seat.classList.add("sheriff");
    const angle = (i / n) * Math.PI * 2 - Math.PI / 2;
    seat.style.left = 50 + 42 * Math.cos(angle) + "%";
    seat.style.top = 50 + 42 * Math.sin(angle) + "%";
    seat.appendChild(el("div", "num", p.id + "号"));
    seat.appendChild(el("div", "role", p.role));
    if (p.sheriff) {
      const crown = el("span", "crown");
      crown.innerHTML = ICONS.crown;
      seat.appendChild(crown);
    }
    seat.appendChild(el("div", "state", p.alive ? (p.sheriff ? "警长" : "存活") : "阵亡"));
    table.appendChild(seat);
  });
}

function renderPhase(state) {
  const icon = $("phaseIcon");
  icon.innerHTML = phaseIconHtml(state.phase);
  icon.className = "phase-icon" + (state.over ? " over" : state.phase.startsWith("night") ? " night" : "");
  $("phaseLabel").textContent = state.over ? `胜方 · ${state.winner}` : state.phase_label;
  $("phaseMeta").textContent = state.over
    ? `共 ${state.round} 轮 · 回放已生成`
    : `第 ${state.round} 轮 · 警长：${state.sheriff_id ? state.sheriff_id + "号" : "无"}`;
  const banner = $("winnerBanner");
  if (state.over) {
    banner.classList.remove("hidden");
    $("winnerText").textContent = `${state.winner}获胜`;
  } else {
    banner.classList.add("hidden");
  }
}

function renderEvents(events) {
  const box = $("events");
  box.innerHTML = "";
  if (!events.length) {
    box.appendChild(emptyNote("暂无事件", ICONS.list));
    return;
  }
  events.forEach((e) => {
    const item = el("div", "ev");
    if (e.phase.startsWith("night")) item.classList.add("night");
    else item.classList.add("day");
    if (e.visibility === "wolf") item.classList.add("wolf");
    if (e.visibility === "wolf_team") item.classList.add("wolf-team");
    if (e.visibility === "hidden") item.classList.add("hidden");
    if (e.visibility === "secret") item.classList.add("secret");
    const iconWrap = el("div", "ev-icon");
    iconWrap.innerHTML = phaseIconHtml(e.phase);
    item.appendChild(iconWrap);
    const body = el("div");
    const head = el("div", "ev-head");
    head.appendChild(el("span", "", `R${e.round} · ${e.phase}`));
    if (VIS[e.visibility]) {
      head.appendChild(el("span", "tag " + e.visibility, VIS[e.visibility]));
    }
    body.appendChild(head);
    body.appendChild(el("div", "ev-text", e.description));
    item.appendChild(body);
    box.appendChild(item);
  });
  box.scrollTop = box.scrollHeight;
}

function renderSpeeches(speeches) {
  const box = $("speech");
  box.innerHTML = "";
  if (!speeches.length) {
    box.appendChild(emptyNote("暂无发言", ICONS.chat));
    return;
  }
  speeches.forEach((s) => {
    const item = el("div", "speech-item");
    item.appendChild(el("div", "who", `第 ${s.round} 轮 · ${s.player_id}号`));
    if (s.persona) {
      item.querySelector(".who").appendChild(el("span", "persona-tag", s.persona));
    }
    item.appendChild(el("div", "txt", s.content || "（沉默）"));
    box.appendChild(item);
  });
  box.scrollTop = box.scrollHeight;
}

function emptyNote(title, iconSvg) {
  const note = el("div", "empty-note");
  const icon = el("div", "", "");
  icon.innerHTML = iconSvg;
  note.appendChild(icon);
  note.appendChild(el("div", "empty-title", title));
  return note;
}

async function renderRuns() {
  try {
    const data = await api("/api/runs");
    const box = $("runs");
    box.innerHTML = "";
    if (!data.runs.length) {
      box.appendChild(emptyNote("暂无回放", ICONS.list));
      return;
    }
    data.runs.forEach((run) => {
      const item = el("div", "run-item");
      const meta = el("div");
      const title = el("div", "run-title");
      const dot = el("span", "camp-dot " + (run.winner === "狼人阵营" ? "wolf" : "good"));
      title.appendChild(dot);
      title.appendChild(el("span", "", `${run.winner} · ${run.rounds} 轮`));
      meta.appendChild(title);
      meta.appendChild(
        el("div", "run-meta", `${run.mode}${run.model && run.mode === "llm" ? " / " + run.model : ""} · ${run.board}`)
      );
      const btn = el("button", "run-load", "载入");
      btn.type = "button";
      btn.addEventListener("click", () => loadReplay(run.name));
      item.appendChild(meta);
      item.appendChild(btn);
      box.appendChild(item);
    });
  } catch (e) {
    /* ignore */
  }
}

async function loadReplay(name) {
  stopAuto();
  if (replayAuto) clearInterval(replayAuto);
  replayAuto = null;
  try {
    const data = await api("/api/replay/" + encodeURIComponent(name));
    replay = data;
    replayIndex = 0;
    gameId = null;
    setLive("replay");
    renderReplay();
    $("statusStrip").textContent = `回放：${data.meta.winner} · ${data.meta.rounds} 轮 · ${data.meta.mode}`;
    setBusy(false);
  } catch (e) {
    alert(e.message);
  }
}

function renderReplay() {
  const aliveMap = {};
  replay.players.forEach((p) => {
    aliveMap[p.id] = true;
  });
  let bell = 0;
  replay.events.slice(0, replayIndex).forEach((e) => {
    if (e.extra && typeof e.extra.bell === "number") bell = e.extra.bell;
    const hasStructured = e.extra && Array.isArray(e.extra.deaths);
    if (hasStructured) {
      e.extra.deaths.forEach((id) => {
        aliveMap[id] = false;
      });
      return;
    }
    const desc = e.description;
    if (desc.includes("反噬出局") && e.actor_id) {
      aliveMap[e.actor_id] = false;
    }
    if (
      e.target_id &&
      (desc.includes("死亡") ||
        desc.includes("被放逐") ||
        desc.includes("带走") ||
        desc.includes("被审判出局"))
    ) {
      aliveMap[e.target_id] = false;
    }
  });
  const players = replay.players.map((p) => ({
    ...p,
    alive: !!aliveMap[p.id],
    sheriff: false,
    name: p.id + "号",
  }));
  renderSeats(players, replay.meta.board);
  renderEvents(replay.events.slice(0, replayIndex));
  renderSpeeches(replay.speeches.slice(0, replayIndex));
  const last = replay.events[Math.max(0, Math.min(replayIndex, replay.events.length - 1))];
  $("phaseLabel").textContent =
    replayIndex >= replay.events.length ? `胜方 · ${replay.meta.winner}` : last ? last.phase : "开始";
  $("phaseMeta").textContent = `回放 ${replayIndex}/${replay.events.length}`;
  $("phaseIcon").innerHTML = phaseIconHtml(replayIndex >= replay.events.length ? "game_over" : last ? last.phase : "sheriff_run");
  $("phaseIcon").className = "phase-icon" + (last && last.phase.startsWith("night") ? " night" : "");
  $("chipRound").textContent = `轮次 ${replay.meta.rounds}`;
  $("chipSheriff").textContent = "回放中";
  $("chipBell").textContent =
    replay.meta.board === "fog_bell_12" ? `钟鸣 ${bell}` : "钟鸣 --";
  $("chipPhase").textContent = replayIndex >= replay.events.length ? "游戏结束" : last ? last.phase : "开始";
  $("chipPhase").className = "phase-chip" + (replayIndex >= replay.events.length ? " over" : last && last.phase.startsWith("night") ? " night" : "");
  $("winnerBanner").classList.toggle("hidden", replayIndex < replay.events.length);
  if (replayIndex >= replay.events.length) {
    const causeLabel = { bell: "钟胜", extermination: "阵营清剿", rounds: "轮数上限" };
    const cause = replay.meta.winner_cause ? " · " + (causeLabel[replay.meta.winner_cause] || replay.meta.winner_cause) : "";
    $("winnerText").textContent = `${replay.meta.winner}获胜${cause}`;
  }
}

function replayStep() {
  if (!replay) return;
  if (replayIndex < replay.events.length) replayIndex += 1;
  renderReplay();
  if (replayIndex >= replay.events.length && replayAuto) {
    clearInterval(replayAuto);
    replayAuto = null;
    setAutoButton(false);
  }
}

document.addEventListener("DOMContentLoaded", init);
