// ⑤ 🆓 무료 크레딧으로 만들기 — 앱을 골라 켜면 하루 무료 몫씩, 이 PC 의 서버가 날마다 이어서 (tools/free_apps.py)
let FREE = null;       // /api/board/free
let freePick = {};     // {보드: 고른 앱} — 켜기 전에 고른 것
const freeOkKey = (app) => `higsmake.freeOk.${app}`;
const freeApp = () => freePick[B.slug] || FREE.daily.app || FREE.default_app;

async function loadFree() {
  const slug = B.slug;
  try {
    const d = await api(`/api/board/free?slug=${encodeURIComponent(slug)}`);
    if (!B || B.slug !== slug) return;
    FREE = d; renderFree();
  } catch {
    $("#freeApps").innerHTML = ""; $("#freeGo").innerHTML = `<p class="hint">무료 크레딧 앱을 불러오지 못했어요 — higsmake 서버를 껐다 켜 주세요.</p>`;
  }
}

function renderFree() {
  const cur = freeApp();
  $("#freeApps").innerHTML = FREE.apps.map((a) => `<button type="button" role="radio" class="app" data-app="${a.id}" aria-checked="${a.id === cur}" ${a.ready ? "" : "disabled"}>
      <b>${esc(a.name)}</b><small>${esc(a.model)}</small>
      <strong>${a.ready ? `하루 무료 ${a.daily_free} ${esc(a.unit)}` : "무료 분량 확인 안 됨"}</strong>
      <small>${a.ready ? `클립당 ${a.clip_cost} (${a.how}) · ${a.plan.todo ? (a.plan.days ? `이 보드 약 ${a.plan.days}일` : "한 장면 값이 하루 무료보다 커요") : "✅ 다 만듦"}` : esc(a.note)}</small>
      ${a.ready ? `<small>${a.balance ? `잔액 ${Number(a.balance.value).toLocaleString()} · ${esc(String(a.balance.at).slice(5, 16).replace("T", " "))} 확인` : "잔액 기록 없음"}</small>` : ""}</button>`).join("");
  document.querySelectorAll("#freeApps .app").forEach((el) => (el.onclick = () => { freePick[B.slug] = el.dataset.app; renderFree(); $(`#freeApps [data-app="${el.dataset.app}"]`).focus(); }));

  const a = FREE.apps.find((x) => x.id === cur), p = a.plan, d = FREE.daily, hour = d.hour ?? FREE.default_hour;
  const on = !!d.on && d.app === cur, other = d.on && d.app !== cur ? FREE.apps.find((x) => x.id === d.app) : null;
  const next = p.scenes.length ? `장면 ${p.scenes.join(", ")} (${p.credits} ${a.unit})` : "";
  const state = !p.todo ? "✅ 모든 장면에 영상이 있어요."
    : !next ? "⚠️ 한 장면 값이 하루 무료보다 커서 만들 수 없어요."
    : on ? `🟢 켜짐 · 날마다 ${hour}시 이후${d.last ? ` · 마지막 ${esc(d.last)}` : ""} · 다음 몫 ${next}.`
    : `오늘 몫 ${next}. 켜면 바로 시작하고, 내일부터 날마다 ${hour}시 이후에 이어서 만들어요.`;
  $("#freeGo").innerHTML = `<div class="final-go">
      <button class="icon-btn big ${on ? "on" : ""}" id="btnFree" aria-pressed="${on}" ${on || next ? "" : "disabled"}><span class="ic" aria-hidden="true">🆓</span><b>${on ? "무료 크레딧으로 자동 제작 중 — 끄기" : "무료 크레딧으로 자동 제작"}</b>
        <small>${esc(a.name)} · 남은 ${p.todo}/${p.total}장면${p.days ? ` · 약 ${p.days}일` : ""} · 0원</small></button>
      <div class="f-opts">
        <label><small>날마다 시작 시각</small><select id="freeHour">${Array.from({ length: 24 }, (_, h) => `<option value="${h}" ${h === hour ? "selected" : ""}>${h}시</option>`).join("")}</select></label>
        <label><small>클립당 ${esc(a.unit)} (${a.how})</small><input type="number" id="freeCost" min="1" step="1" value="${a.clip_cost}"></label>
        <label class="ok"><input type="checkbox" id="freeOk" ${localStorage.getItem(freeOkKey(cur)) === "1" ? "checked" : ""}> ${esc(a.name)} 무료 크레딧 사용을 허락합니다 <small>(충전 · 구독은 안 함)</small></label>
      </div>
      <p class="hint">${state}${other ? ` <b>지금은 ${esc(other.name)} 로 켜져 있어요 — 켜면 이 앱으로 바뀌어요.</b>` : ""} 이 PC 와 서버가 켜져 있어야 하고, 브라우저에 <a href="${esc(a.url)}" target="_blank" rel="noopener">${esc(a.name)} ↗</a> 로그인이 필요해요. 장면 영상이 다 모이면 final.mp4 로 이어 붙여요.</p></div>`;

  $("#freeOk").onchange = (e) => e.target.checked ? localStorage.setItem(freeOkKey(cur), "1") : localStorage.removeItem(freeOkKey(cur));
  $("#freeHour").onchange = (e) => { if (on) freePost({ on: true, app: cur, hour: +e.target.value, confirm: true }, "시작 시각을 바꿨어요"); else FREE.daily.hour = +e.target.value, renderFree(); };
  $("#freeCost").onchange = async (e) => {
    try { FREE = await post("/api/board/free-cost", { slug: B.slug, app: cur, value: +e.target.value }); } catch (err) { toast(err.message); }
    renderFree();
  };
  $("#btnFree").onclick = async (e) => {
    ripple(e);
    if (on) return freePost({ on: false }, "자동 제작을 껐어요 — 이미 시작한 작업은 끝까지 해요");
    if (!$("#freeOk").checked) return toast(`「${a.name} 무료 크레딧 사용을 허락합니다」에 체크해 주세요`);
    const h = +$("#freeHour").value;
    if (dirty) await save();
    freePost({ on: true, app: cur, hour: h, confirm: true });
  };
}

async function freePost(body, msg) {
  try {
    const r = await post("/api/board/free", { slug: B.slug, ...body });
    toast(msg || (r.job ? `🆓 오늘 몫(장면 ${r.job.scenes.join(", ")})을 시작했어요` : `🆓 켰어요 — ${r.note}`));
  } catch (err) { toast(err.message); }
  await loadFree(); loadJobs();
}
