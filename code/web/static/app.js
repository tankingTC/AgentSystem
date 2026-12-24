// 工作台交互：健康状态、智能处理、确认决策（含执行结果反馈）、待办、批量、角标

// ===== 中文标签（与 web/labels.py 保持同一口径，按语境分组）=====
const LABELS = {
  intent:  {notice: "通知", todo: "待办", meeting: "会议", general: "普通"},
  email:   {received: "已接收", processing: "处理中", waiting_confirm: "待确认",
            processed: "已处理", done: "已完成"},
  todo:    {pending: "待处理", in_progress: "进行中", done: "已完成"},
  confirm: {pending: "待确认", approved: "已批准", rejected: "已拒绝"},
  draft:   {draft: "草稿", sent: "已发送"},
  mem:     {working: "工作记忆", episodic: "情景记忆", longterm: "长期记忆"},
  remind:  {waiting: "待提醒", fired: "已到点", done: "已完成"},
  kind:    {event: "日程", reminder: "提醒"},
  source:  {agent: "智能体", gold: "人工标注"},
};
function zh(group, v) {
  if (v == null) return "";
  const t = LABELS[group];
  return t ? (t[v] ?? v) : v;
}

function escHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => (
    {"&": "&amp;", "<": "&lt;", ">": "&gt;",
     '"': "&quot;", "'": "&#39;"}[c]));
}

// ===== 时间友好化（与 web/timefmt.py 一致）=====
const WEEK = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"];
function pad2(n) { return String(n).padStart(2, "0"); }
function parseISO(s) {
  if (!s) return null;
  const dt = new Date(s);
  if (isNaN(dt)) return null;
  return {dt, hasTime: s.includes("T")};
}
function friendlyTime(s) {
  const p = parseISO(s);
  if (!p) return s || "";
  const d = p.dt;
  const wk = WEEK[(d.getDay() + 6) % 7];
  if (p.hasTime) {
    return `${d.getMonth() + 1}月${d.getDate()}日 ${wk} ${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
  }
  return `${d.getMonth() + 1}月${d.getDate()}日 ${wk}`;
}
function relativeTime(s) {
  const p = parseISO(s);
  if (!p) return "";
  const now = new Date();
  const day = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate());
  const diff = Math.round((day(p.dt) - day(now)) / 86400000);
  if (diff < 0) return "已逾期";
  if (diff === 0) {
    if (p.hasTime && p.dt < now) return "已逾期";
    return "今天";
  }
  if (diff === 1) return "明天";
  return `${diff}天后`;
}

function toast(msg) {
  let el = document.querySelector(".toast");
  if (!el) {
    el = document.createElement("div");
    el.className = "toast";
    document.body.appendChild(el);
  }
  el.textContent = msg;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 2400);
}

async function postJSON(url, body) {
  const resp = await fetch(url, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(body || {}),
  });
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.error || "请求失败");
  return data;
}

// ===== 通用按钮 loading：禁用防重复，失败后恢复 =====
async function withButton(btn, fn) {
  if (!btn) return fn();
  if (btn.disabled) return;
  const original = btn.textContent;
  btn.disabled = true;
  btn.classList.add("loading");
  btn.textContent = "处理中…";
  try {
    await fn();
  } catch (e) {
    toast("操作失败: " + e.message);
  } finally {
    btn.disabled = false;
    btn.classList.remove("loading");
    btn.textContent = original;
  }
}

// ===== 邮件智能处理：局部更新卡片状态 =====
async function runEmail(id, btn) {
  await withButton(btn, async () => {
    const r = await postJSON(`/api/emails/${id}/run`);
    toast(r.n_confirm > 0
      ? `处理完成，产生 ${r.n_confirm} 个待确认写操作`
      : "处理完成");
    const card = document.querySelector(`.mail-card[data-id="${id}"]`);
    if (card) {
      const foot = card.querySelector(".card-foot .badge");
      if (foot) {
        foot.className = `badge ${r.status}`;
        foot.textContent = zh("email", r.status);
      }
    }
    loadCounts();
  });
}

// ===== 确认决策：原地展示真实执行结果反馈 =====
function showFeedback(card, feedback) {
  const icon = feedback.level === "ok" ? "✓"
    : feedback.level === "warn" ? "!" : "×";
  const lines = (feedback.lines || []).map((l) => `
    <div class="fb-line"><span class="fb-label">${escHtml(l.label)}</span>
      <span class="fb-value">${escHtml(l.value)}</span></div>`).join("");
  card.classList.add("result", `level-${feedback.level}`);
  card.innerHTML = `
    <div class="feedback">
      <span class="fb-icon">${icon}</span>
      <div class="fb-body">
        <div class="fb-head">${escHtml(feedback.head)}</div>
        ${lines}
      </div>
      <button class="btn sm ghost fb-close" onclick="closeResult(this)">关闭</button>
    </div>`;
}

function closeResult(btn) {
  const card = btn.closest(".confirm-card");
  if (card) card.remove();
  maybeEmptyPending();
}

function maybeEmptyPending() {
  setTimeout(() => {
    const list = document.getElementById("pending-list");
    if (!list || list.querySelectorAll(".confirm-card").length > 0) return;
    const panel = list.closest(".panel");
    const bar = panel.querySelector(".batch-bar");
    if (bar) bar.remove();
    list.remove();
    panel.insertAdjacentHTML(
      "beforeend",
      '<div class="empty"><span class="empty-icon">◔</span><p>没有待确认的操作</p></div>'
    );
  }, 200);
}

async function decide(id, approve, btn) {
  await withButton(btn, async () => {
    const r = await postJSON(`/api/confirms/${id}/decide`, {approve});
    const card = btn.closest(".confirm-card");
    showFeedback(card, r.feedback);
    toast(approve ? "已执行，可查看执行结果" : "已拒绝");
    loadCounts();
  });
}

// ===== 批量批准 / 拒绝 + 全部关闭 =====
function initBatchBar() {
  const checkAll = document.getElementById("check-all");
  if (!checkAll) return;
  const boxes = () => Array.from(document.querySelectorAll(".confirm-check-box"));
  const batchApprove = document.getElementById("batch-approve");
  const batchReject = document.getElementById("batch-reject");
  const closeAll = document.getElementById("close-all");
  const countEl = document.getElementById("selected-count");

  const selected = () =>
    boxes().filter((b) => b.checked).map((b) => Number(b.value));
  function refresh() {
    const sel = selected();
    countEl.textContent = sel.length;
    batchApprove.disabled = sel.length === 0;
    batchReject.disabled = sel.length === 0;
    checkAll.checked = sel.length > 0 && sel.length === boxes().length;
  }
  checkAll.addEventListener("change", () => {
    boxes().forEach((b) => (b.checked = checkAll.checked));
    refresh();
  });
  boxes().forEach((b) => b.addEventListener("change", refresh));

  function enterCloseAllMode() {
    const bar = document.querySelector(".batch-bar");
    bar.querySelector(".check-all").style.display = "none";
    countEl.style.display = "none";
    batchApprove.style.display = "none";
    batchReject.style.display = "none";
    closeAll.style.display = "";
  }

  async function runBatch(approve, btn) {
    await withButton(btn, async () => {
      const ids = selected();
      if (ids.length === 0) return;
      const r = await postJSON("/api/confirms/batch", {ids, approve});
      r.items.forEach((it) => {
        const card = document.querySelector(
          `.confirm-card[data-id="${it.confirm_id}"]`);
        if (card) showFeedback(card, it.feedback);
      });
      enterCloseAllMode();
      toast(r.failed_count > 0
        ? `已处理 ${r.done_count} 项，${r.failed_count} 项失败`
        : `已处理 ${r.done_count} 项，可查看执行结果`);
      loadCounts();
    });
  }
  batchApprove.addEventListener("click", () => runBatch(true, batchApprove));
  batchReject.addEventListener("click", () => runBatch(false, batchReject));
  closeAll.addEventListener("click", () => {
    document.querySelectorAll(".confirm-card.result")
      .forEach((c) => c.remove());
    maybeEmptyPending();
  });
}

// ===== 待办状态变更：生成确认请求 + 角标更新 =====
async function changeTodoStatus(id, status, sel) {
  if (!status) return;
  try {
    const r = await postJSON(`/api/todos/${id}/status`, {status});
    toast(r.message);
    if (sel) sel.value = "";
    loadCounts();
  } catch (e) {
    toast("操作失败: " + e.message);
    if (sel) sel.value = "";
  }
}

async function refreshHealth() {
  const el = document.getElementById("health");
  if (!el) return;
  try {
    const r = await fetch("/api/health").then((x) => x.json());
    const mode = r.llm_enabled ? "真实大模型" : "离线模式";
    el.innerHTML = `<span class="dot ${r.llm_enabled ? "on" : "off"}"></span>${mode}`;
  } catch (e) {
    el.textContent = "服务不可用";
  }
}

// ===== 导航数量角标 =====
function setBadge(id, n) {
  const el = document.getElementById(id);
  if (!el) return;
  if (n > 0) { el.textContent = n; el.style.display = ""; }
  else { el.style.display = "none"; }
}
async function loadCounts() {
  try {
    const c = await fetch("/api/counts").then((x) => x.json());
    setBadge("nav-todo", c.open_todo);
    setBadge("nav-reminder", c.due_reminder);
    setBadge("nav-confirm", c.pending_confirm);
  } catch (e) { /* 角标加载失败不影响主功能 */ }
}

refreshHealth();
loadCounts();
initBatchBar();
