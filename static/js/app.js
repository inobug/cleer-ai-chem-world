"use strict";

const $ = (sel) => document.querySelector(sel);
const api = async (url, opts) => {
  const res = await fetch(url, opts);
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, data };
};

let STATE = { tasks: [], taskKey: "" };

/* ------------------------------------------------------------------ */
/* Component table                                                     */
/* ------------------------------------------------------------------ */
function addCompRow(name = "", frac = "") {
  const row = document.createElement("div");
  row.className = "comp-row";
  row.innerHTML = `
    <input class="comp-name" type="text" placeholder="如 乙醇 或 SMILES" value="${name}" />
    <input class="comp-frac" type="text" placeholder="0.00" value="${frac}" />
    <button class="comp-del" title="删除">🗑</button>`;
  row.querySelector(".comp-del").onclick = () => row.remove();
  $("#comp-rows").appendChild(row);
}

// Serialise the table back into app.py's "a | b" parameter strings.
function readComponents() {
  const names = [...document.querySelectorAll(".comp-name")].map((i) => i.value.trim()).filter(Boolean);
  const fracs = [...document.querySelectorAll(".comp-frac")].map((i) => i.value.trim()).filter(Boolean);
  return { components: names.join(" | "), fractions: fracs.join(" | ") };
}

/* ------------------------------------------------------------------ */
/* Chat                                                                */
/* ------------------------------------------------------------------ */
function nowTime() {
  const d = new Date();
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}
function esc(s) {
  return String(s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
}

function addUserMsg(text) {
  const chat = $("#chat");
  const el = document.createElement("div");
  el.className = "msg user";
  el.innerHTML = `<div class="bubble">${esc(text)}</div><div class="msg-time">${nowTime()}</div>`;
  chat.appendChild(el);
  chat.scrollTop = chat.scrollHeight;
}

function addBotMsg(text, { pending = false } = {}) {
  const chat = $("#chat");
  const el = document.createElement("div");
  el.className = "msg bot";
  el.innerHTML = `
    <div class="bot-head">
      <span class="bot-avatar">⌬</span>
      <span class="bot-name">Chem AI 助手</span>
      ${pending ? '<span class="bot-done">分析中…</span>' : '<span class="bot-done">✓ 已完成分析</span>'}
    </div>
    <div class="bot-body">${pending ? "正在生成分析…" : esc(text)}</div>`;
  chat.appendChild(el);
  chat.scrollTop = chat.scrollHeight;
  return el;
}

async function sendChat() {
  const input = $("#chat-input");
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  input.style.height = "auto";
  addUserMsg(text);
  const pending = addBotMsg("", { pending: true });
  const { ok, data } = await api("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: text }),
  });
  pending.remove();
  addBotMsg(ok ? data.assistant || "(空回复)" : data.error || "请求失败");
}

async function clearChat() {
  await api("/api/chat/reset", { method: "POST" });
  $("#chat").innerHTML = "";
  addBotMsg("欢迎来到 Chem World。你可以先运行一个任务，也可以直接开始提问。");
  $("#result-value").textContent = "等待运行";
  $("#unit-hint").textContent = STATE.currentUnit || "";
  $("#resolved-box").textContent = "运行预测后显示。";
  $("#run-status").textContent = "会话已重置。";
}

/* ------------------------------------------------------------------ */
/* Predict                                                             */
/* ------------------------------------------------------------------ */
async function runPredict() {
  const btn = $("#btn-run");
  btn.disabled = true;
  const prev = btn.textContent;
  btn.textContent = "运行中…";
  $("#run-status").textContent = "运行中…";

  const { components, fractions } = readComponents();
  const payload = {
    task_key: STATE.taskKey,
    components,
    fractions,
    context: $("#context").value,
    analysis_goal: $("#analysis-goal").value,
  };
  addUserMsg(`[预测任务] ${payload.analysis_goal || "运行性质预测并分析结果"}`);
  const pending = addBotMsg("", { pending: true });

  const { ok, data } = await api("/api/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  pending.remove();
  btn.disabled = false;
  btn.textContent = prev;

  if (!ok) {
    addBotMsg(data.error || "预测失败");
    $("#run-status").textContent = data.error || "预测失败";
    return;
  }
  const task = STATE.tasks.find((t) => t.key === STATE.taskKey);
  $("#result-metric-label").textContent = task ? task.property : "预测值";
  $("#result-value").textContent = data.prediction ?? "—";
  if (data.unit_hint) $("#unit-hint").textContent = data.unit_hint;
  if (data.resolved && data.resolved.length) {
    $("#resolved-box").textContent = data.resolved
      .map((r) => `${r.input}  →  ${r.smiles}  /  ${r.source}`)
      .join("\n");
  }
  $("#run-status").textContent = data.status || "完成";
  addBotMsg(data.analysis || "");
}

/* ------------------------------------------------------------------ */
/* Task meta / demo                                                    */
/* ------------------------------------------------------------------ */
function updateTaskMeta(task) {
  if (!task) return;
  STATE.currentUnit = task.unit_hint || "";
  $("#task-summary").textContent = task.summary || "—";
  $("#unit-hint").textContent = task.unit_hint || "";
}

function fillDemoInputs(demo) {
  if (!demo) return;
  const names = (demo.components || "").split(/\||\n/).map((s) => s.trim()).filter(Boolean);
  const fracs = (demo.fractions || "").split(/\||\n/).map((s) => s.trim()).filter(Boolean);
  $("#comp-rows").innerHTML = "";
  const n = Math.max(names.length, fracs.length, 1);
  for (let i = 0; i < n; i++) addCompRow(names[i] || "", fracs[i] || "");
  if (demo.context != null) $("#context").value = demo.context;
  if (demo.analysis_goal != null) {
    $("#analysis-goal").value = demo.analysis_goal;
    $("#goal-count").textContent = demo.analysis_goal.length;
  }
}

async function fillDemoFromServer() {
  if (!STATE.taskKey) { $("#run-status").textContent = "暂无任务，放入 config/ 后可填示例。"; return; }
  const { ok, data } = await api(`/api/demo/${STATE.taskKey}`);
  if (ok) fillDemoInputs(data);
}

/* ------------------------------------------------------------------ */
/* Init                                                                */
/* ------------------------------------------------------------------ */
async function loadTasks() {
  const { ok, data } = await api("/api/tasks");
  if (!ok) return;
  STATE.tasks = data.tasks || [];
  STATE.taskKey = data.default || (STATE.tasks[0] && STATE.tasks[0].key) || "";

  const sel = $("#task-select");
  if (STATE.tasks.length) {
    sel.innerHTML = STATE.tasks.map((t) => `<option value="${t.key}">${t.label}</option>`).join("");
    sel.value = STATE.taskKey;
    updateTaskMeta(STATE.tasks.find((t) => t.key === STATE.taskKey));
    fillDemoFromServer();
  } else {
    sel.innerHTML = `<option value="">（暂无任务，放入 config/ 后重载）</option>`;
    $("#task-summary").textContent = "放入 CheMixHub 的 config/ 与 outputs/ 后，任务列表会自动出现。";
    const st = data.status || {};
    const miss = [];
    if (!st.omegaconf) miss.push("omegaconf");
    if (!st.agents) miss.push("agents/");
    if (!st.config_dir) miss.push("config/");
    if (!st.outputs_dir) miss.push("outputs/");
    const b = $("#dep-banner");
    b.classList.remove("hidden");
    b.innerHTML = `⚠ 演示模式：界面已就绪，但预测/对话需要真实依赖。缺少：${miss.join("、") || "任务配置"}。放入后重载即可。`;
  }

  sel.onchange = async () => {
    STATE.taskKey = sel.value;
    updateTaskMeta(STATE.tasks.find((t) => t.key === STATE.taskKey));
    const { ok, data } = await api(`/api/demo/${STATE.taskKey}`);
    if (ok) fillDemoInputs(data);
  };
}

function init() {
  addCompRow("乙醇", "0.65");
  addCompRow("水", "0.35");
  $("#btn-add-comp").onclick = () => addCompRow();

  const goal = $("#analysis-goal");
  const updateCount = () => ($("#goal-count").textContent = goal.value.length);
  goal.addEventListener("input", updateCount);

  const ci = $("#chat-input");
  ci.addEventListener("input", () => { ci.style.height = "auto"; ci.style.height = ci.scrollHeight + "px"; });
  ci.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendChat(); }
  });

  $("#btn-run").onclick = runPredict;
  $("#btn-fill-demo").onclick = fillDemoFromServer;
  $("#btn-send").onclick = sendChat;
  $("#btn-clear").onclick = clearChat;

  addBotMsg("欢迎来到 Chem World。你可以先运行一个任务，也可以直接开始提问。");
  loadTasks();
}

document.addEventListener("DOMContentLoaded", init);
