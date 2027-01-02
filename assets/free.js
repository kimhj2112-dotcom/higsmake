// 🆓 무료 크레딧으로 만들기 — ③ · ⑤ 탭이 같은 「만들 앱」을 쓴다 (tools/free_apps.py)
// 무료 앱을 고르면 🎬 · ▶ 버튼이 그 앱의 무료 몫으로 만든다 — 힉스필드 체크 대신 「<앱> 무료 크레딧 사용을 허락합니다」 를 묻는다.
// 앱마다 따로 켜고 시작 시각을 정하면, 이 PC 의 서버가 날마다 그 앱의 하루 무료 몫씩 이어서 만든다.
let FREE = null;       // /api/board/free
const HIGGS = "higgsfield";
const makeKey = () => `higsmake.makeApp.${B.slug}`;

async function loadFree() {
  const slug = B.slug;
  try {
    const d = await api(`/api/board/free?slug=${encodeURIComponent(slug)}`);
    if (!B || B.slug !== slug) return;
    FREE = d;
    const want = qs.get("app"); // ?app=dreamina 로 열면 그 앱을 고른 채로
    if (want && (want === HIGGS || freeApp(want)?.ready)) localStorage.setItem(makeKey(), want);
  } catch {
    FREE = null;
  }
  renderFree();
}

const freeApp = (id) => FREE && FREE.apps.find((a) => a.id === id);
const onApps = () => (FREE ? FREE.apps.filter((a) => a.daily && a.daily.on) : []);

// 고른 앱 — 적어 둔 값 → 이 보드에 켜 둔 무료 앱 → 힉스필드
function makeApp() {
  const kept = localStorage.getItem(makeKey());
  if (kept === HIGGS || (kept && freeApp(kept)?.ready)) return kept;
  return onApps()[0]?.id || HIGGS;
}
function pickApp(id) {
  localStorage.setItem(makeKey(), id);
  renderFree();
}

// 무료 크레딧 사용 허락 — 보드 · 앱마다 기억. 날마다 자동이 켜져 있으면 이미 허락한 것, 체크를 풀면 자동도 끈다.
const freeOkKey = (a) => `higsmake.freeOk.${B.slug}.${a.id}`;
const freeOk = (a) => !!a.daily?.on || localStorage.getItem(freeOkKey(a)) === "1";
const freeOkHTML = (a) => `<label class="ok free-ok"><input type="checkbox" class="freeOk" ${freeOk(a) ? "checked" : ""}> <span>${esc(a.name)} 무료 크레딧 사용을 허락합니다 <small>(하루 무료 ${a.daily_free} ${esc(a.unit)} 안에서만 · 날마다 자동 포함 · 충전·구독은 안 함 · 이 보드에서 기억)</small></span></label>`;
function bindFreeOk(a) {
  document.querySelectorAll(".freeOk").forEach((el) => (el.onchange = () => {
    const ok = el.checked;
    if (ok) localStorage.setItem(freeOkKey(a), "1"); else localStorage.removeItem(freeOkKey(a));
    document.querySelectorAll(".freeOk").forEach((x) => (x.checked = ok)); // ③ · ⑤ 탭을 같게
    if (!ok && a.daily?.on) freePost({ app: a.id, on: false }, `허락을 풀어서 ${a.name} 자동 제작을 껐어요 — 이미 시작한 작업은 끝까지 해요`);
  }));
}

function appCard(a, cur) {
  if (a.id === HIGGS) {
    return `<button type="button" role="radio" class="app" data-app="${HIGGS}" aria-checked="${cur === HIGGS}">
      <b>힉스필드</b><small>${esc($("#vModel").selectedOptions[0]?.textContent || "영상 모델")}</small>
      <strong>유료 크레딧</strong><small>밑그림 → 이미지 → 영상 · 한도와 「크레딧 사용」 체크가 필요해요</small></button>`;
  }
  const d = a.daily || {}, on = !!d.on;
  return `<button type="button" role="radio" class="app ${on ? "is-on" : ""}" data-app="${a.id}" aria-checked="${a.id === cur}" ${a.ready ? "" : "disabled"}>
      <b>🆓 ${esc(a.name)}</b><small>${esc(a.model)}</small>
      <strong>${a.ready ? `하루 무료 ${a.daily_free} ${esc(a.unit)}` : "무료 분량 확인 안 됨"}</strong>
      <small>${a.ready ? `클립당 ${a.clip_cost} (${a.how}) · ${a.plan.todo ? (a.plan.days ? `이 앱만으로 약 ${a.plan.days}일` : "한 장면 값이 하루 무료보다 커요") : "✅ 다 만듦"}` : esc(a.note)}</small>
      ${a.ready ? `<small>${a.balance ? `잔액 ${Number(a.balance.value).toLocaleString()} · ${esc(String(a.balance.at).slice(5, 16).replace("T", " "))} 확인` : "잔액 기록 없음"}</small>` : ""}
      ${on ? `<span class="on-tag">🟢 날마다 ${d.hour ?? FREE.default_hour}시${d.last ? ` · 마지막 ${esc(d.last.slice(5))}` : ""}</span>` : ""}</button>`;
}

function cardsHTML(cur) {
  return [{ id: HIGGS }, ...FREE.apps].map((a) => appCard(a, cur)).join("");
}
function bindCards(root) {
  root.querySelectorAll(".app").forEach((el) => (el.onclick = () => { pickApp(el.dataset.app); root.querySelector(`[data-app="${el.dataset.app}"]`)?.focus(); }));
}

function renderFree() {
  if (!B) return;
  if (!FREE) {
    $("#freeApps").innerHTML = ""; $("#makeApps3").innerHTML = ""; $("#freeOk3").innerHTML = "";
    $("#freeGo").innerHTML = `<p class="hint">무료 크레딧 앱을 불러오지 못했어요 — higsmake 서버를 껐다 켜 주세요.</p>`;
    $("#higgsVideo").hidden = false; $("#finalOpts").hidden = false;
    return;
  }
  const cur = makeApp(), free = cur !== HIGGS;
  ["#freeApps", "#makeApps3"].forEach((id) => { $(id).innerHTML = cardsHTML(cur); bindCards($(id)); });
  $("#higgsVideo").hidden = free;
  $("#finalOpts").hidden = free;
  renderFinalButton(cur);
  $("#freeGo").innerHTML = free ? freePanel(freeApp(cur)) : `<p class="hint">힉스필드로 만들어요 — 아래 「힉스필드로 만들기」에서 크레딧 한도를 정하고 「크레딧 사용」에 체크해 주세요. 무료로 만들려면 위에서 🆓 앱을 고르세요.</p>`;
  $("#freeOk3").innerHTML = free ? freeOkHTML(freeApp(cur)) : "";
  if (free) { bindPanel(freeApp(cur)); bindFreeOk(freeApp(cur)); }
}

// ③ 🎬 버튼 — 무료 앱을 고르면 그 앱으로 (힉스필드 크레딧 안 씀)
function renderFinalButton(cur) {
  const btn = $("#btnFinal"), a = freeApp(cur);
  if (!a) {
    btn.innerHTML = `<span class="ic" aria-hidden="true">🎬</span><b>최종 영상 만들기</b><small>힉스필드 · 밑그림 → 장면 이미지 → 영상 → final.mp4 · 한 번에</small>`;
    return;
  }
  const on = !!a.daily?.on;
  btn.innerHTML = `<span class="ic" aria-hidden="true">🆓</span><b>${esc(a.name)} 무료 크레딧으로 만들기</b><small>${esc(a.model)} · 오늘 몫 ${a.plan.scenes.length}장면${on ? " · 날마다 자동 켜짐" : " · 누르면 날마다 자동도 켜져요"} · 0원</small>`;
  btn.title = `${a.name} 의 하루 무료 몫으로 장면 영상을 만들어요 — 힉스필드 크레딧은 쓰지 않아요`;
  btn.disabled = !a.plan.scenes.length || !B.scenes.some((s) => s.blockout);
}

function freePanel(a) {
  const p = a.plan, d = a.daily || {}, on = !!d.on, hour = d.hour ?? FREE.default_hour;
  const next = p.scenes.length ? `장면 ${p.scenes.join(", ")} (${p.credits} ${a.unit})` : "";
  const today = new Date().toLocaleDateString("sv-SE");
  const state = !p.todo ? "✅ 모든 장면에 영상이 있어요."
    : !next ? "⚠️ 한 장면 값이 하루 무료보다 커서 만들 수 없어요."
    : on ? `🟢 ${esc(a.name)} 켜짐 · 날마다 ${hour}시 이후${d.last ? ` · 마지막 ${esc(d.last)}` : ""} · 다음 몫 ${next}.`
    : `오늘 몫 ${next}. 켜면 바로 시작하고, 내일부터 날마다 ${hour}시 이후에 이어서 만들어요.`;
  const others = onApps().filter((x) => x.id !== a.id);
  return `<div class="final-go">
      <button class="icon-btn big ${on ? "on" : ""}" id="btnFree" aria-pressed="${on}" ${on || next ? "" : "disabled"}><span class="ic" aria-hidden="true">🆓</span><b>${on ? `${esc(a.name)} 날마다 자동 제작 중 — 끄기` : `${esc(a.name)} 무료로 날마다 자동 제작`}</b>
        <small>${esc(a.model)} · 남은 ${p.todo}/${p.total}장면${p.days ? ` · 이 앱만으로 약 ${p.days}일` : ""} · 0원</small></button>
      <div class="f-opts">
        ${freeOkHTML(a)}
        <label><small>${esc(a.name)} 날마다 시작 시각</small><select id="freeHour">${Array.from({ length: 24 }, (_, h) => `<option value="${h}" ${h === hour ? "selected" : ""}>${h}시</option>`).join("")}</select></label>
        <label><small>클립당 ${esc(a.unit)} (${a.how})</small><input type="number" id="freeCost" min="1" step="1" value="${a.clip_cost}"></label>
        ${on && next && d.last !== today ? `<button class="btn" id="btnFreeNow">▶ 오늘 몫 지금 만들기</button>` : ""}
      </div>
      <p class="hint">${state} ${esc(a.note)}.${others.length ? ` <b>함께 켜진 앱: ${others.map((x) => `${esc(x.name)} ${x.daily.hour ?? FREE.default_hour}시`).join(" · ")}</b> — 앱마다 하루 무료 몫이 따로라서, 한 앱이 끝나면 다음 앱이 남은 장면을 이어서 만들어요.` : " 다른 🆓 앱도 골라 켜 두면 앱마다 하루 무료 몫을 더 써서 빨리 끝나요."}
        이 PC 와 서버가 켜져 있어야 하고, 브라우저에 <a href="${esc(a.url)}" target="_blank" rel="noopener">${esc(a.name)} ↗</a> 로그인이 필요해요. 구매 · 충전 · 구독은 하지 않아요. 장면 영상이 다 모이면 final.mp4 로 이어 붙여요.</p></div>`;
}

function bindPanel(a) {
  const on = !!a.daily?.on;
  $("#freeHour").onchange = (e) => {
    const h = +e.target.value;
    if (on) freePost({ app: a.id, on: true, hour: h }, `${a.name} 시작 시각을 ${h}시로 바꿨어요`);
    else { a.daily = { ...(a.daily || {}), hour: h }; renderFree(); }
  };
  $("#freeCost").onchange = async (e) => {
    try { FREE = await post("/api/board/free-cost", { slug: B.slug, app: a.id, value: +e.target.value }); } catch (err) { toast(err.message); }
    renderFree();
  };
  $("#btnFree").onclick = (e) => {
    ripple(e);
    if (on) return freePost({ app: a.id, on: false }, `${a.name} 자동 제작을 껐어요 — 이미 시작한 작업은 끝까지 해요`);
    freeStart(a);
  };
  const now = $("#btnFreeNow");
  if (now) now.onclick = (e) => { ripple(e); freePost({ app: a.id, on: true, hour: a.daily.hour ?? FREE.default_hour, now: true }); };
}

// 켜고 오늘 몫을 바로 시작 (③ 🎬 · ⑤ 🆓 버튼 둘 다)
async function freeStart(a) {
  if (!freeOk(a)) {
    [...document.querySelectorAll(".freeOk")].find((x) => x.offsetParent)?.focus();
    return toast(`「${a.name} 무료 크레딧 사용을 허락합니다」에 체크해 주세요 — 이 보드에서 기억해요`);
  }
  if (dirty) await save();
  const hour = +($("#freeHour")?.value ?? a.daily?.hour ?? FREE.default_hour);
  await freePost({ app: a.id, on: true, hour, now: true, confirm: true });
}

async function freePost(body, msg) {
  try {
    const r = await post("/api/board/free", { slug: B.slug, ...body });
    toast(msg || (r.job ? `🆓 ${freeApp(body.app)?.name || ""} 오늘 몫(장면 ${r.job.scenes.join(", ")})을 시작했어요` : `🆓 켰어요 — ${r.note}`));
  } catch (err) { toast(err.message); }
  await loadFree(); loadJobs();
}
