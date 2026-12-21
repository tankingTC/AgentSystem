// 工作台交互：健康状态、智能处理、确认决策、待办状态变更

function toast(msg) {
  let el = document.querySelector(".toast");
  if (!el) {
    el = document.createElement("div");
    el.className = "toast";
    document.body.appendChild(el);
  }
  el.textContent = msg;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 2200);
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

async function runEmail(id) {
  try {
    const r = await postJSON(`/api/emails/${id}/run`);
    if (r.n_confirm > 0) {
      toast(`处理完成，产生 ${r.n_confirm} 个待确认写操作`);
    } else {
      toast("处理完成");
    }
    setTimeout(() => location.reload(), 900);
  } catch (e) {
    toast("处理失败: " + e.message);
  }
}

async function decide(id, approve) {
  try {
    await postJSON(`/api/confirms/${id}/decide`, {approve});
    toast(approve ? "已批准并执行" : "已拒绝");
    setTimeout(() => location.reload(), 800);
  } catch (e) {
    toast("操作失败: " + e.message);
  }
}

async function changeTodoStatus(id, status) {
  if (!status) return;
  try {
    const r = await postJSON(`/api/todos/${id}/status`, {status});
    toast(r.message);
  } catch (e) {
    toast("操作失败: " + e.message);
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

refreshHealth();
