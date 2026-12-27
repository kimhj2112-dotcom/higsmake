// 메인 화면: 쇼츠 만들기 버튼 · 진행 상황 · 완성된 쇼츠
let serverOk = true;
let lastDone = null;

async function loadShorts() {
  let list = [];
  try { list = (await api("api/shorts")).shorts; }
  catch { serverOk = false; try { list = (await (await fetch("shorts/index.json")).json()).shorts; } catch {} }
  $("#count").textContent = `${list.length}편`;
  $("#grid").innerHTML = list.length ? list.map((s, i) => `
    <a class="card reveal" style="--d:${i}" href="short.html?slug=${encodeURIComponent(s.slug)}">
      <div class="thumb">
        ${s.thumb ? `<img src="${esc(s.thumb)}" alt="" loading="lazy">` : ""}
        ${s.video ? `<video muted loop playsinline preload="none" data-src="${esc(s.video)}"></video>` : ""}
        ${s.duration ? `<span class="dur">0:${String(Math.round(s.duration)).padStart(2, "0")}</span>` : ""}
      </div>
      <div class="body">
        <div class="meta"><span>${esc(s.date)}</span>${s.category ? `<span>· ${esc(s.category)}</span>` : ""}${s.variant ? `<span class="chip v">v${esc(s.variant.version)} · ${esc(s.variant_labels?.look || s.variant.look || s.variant.motion)}</span>` : ""}</div>
        <h3>${esc(s.title)}</h3>
        <div class="meta">${Object.entries(s.uploads || {}).filter(([, u]) => u.status === "uploaded").map(([p]) => `<span class="chip ok">${esc(p)}</span>`).join("") || (s.video ? `<span class="chip">올리기 전</span>` : `<span class="chip">렌더 전</span>`)}</div>
      </div>
    </a>`).join("") : `<div class="empty">아직 완성된 쇼츠가 없어요. 위의 <b>쇼츠 만들기</b>를 눌러 보세요.</div>`;
  // 마우스를 올리면 미리보기 재생 (움직임 줄이기 설정이면 안 함)
  if (!REDUCED) document.querySelectorAll(".card").forEach((c) => {
    const v = $("video", c); if (!v) return;
    c.addEventListener("mouseenter", () => { if (!v.src) v.src = v.dataset.src; v.play().then(() => v.classList.add("ready")).catch(() => {}); });
    c.addEventListener("mouseleave", () => { v.pause(); v.classList.remove("ready"); });
  });
  const first = list.find((s) => s.video);
  if (first) $("#heroPhone").innerHTML = REDUCED
    ? `<img src="${esc(first.thumb)}" alt="${esc(first.title)}">`
    : `<video src="${esc(first.video)}" poster="${esc(first.thumb)}" muted autoplay loop playsinline aria-label="${esc(first.title)}"></video>`;
  observe();
}

// 장면 보드 — 대본(장면 글) → 장면표 → 덩어리 모션 → 🎬 최종 영상. 어디까지 왔는지 보여 주고 그 탭으로 이어 간다
const B_FLOW = [["table", "장면표"], ["motion", "덩어리 모션"], ["sketch", "밑그림"], ["image", "장면 이미지"], ["video", "영상"], ["final", "final.mp4"]];
const B_TAB = { table: 1, edit: 2, motion: 3, sketch: 3, image: 4, video: 5, done: 5 };
async function loadBoards() {
  let list = [];
  try { list = (await api("api/boards")).boards || []; } catch { return; }
  if (!list.length) return;
  $("#boards").hidden = false;
  const top = list[0], r = $("#resume");
  r.hidden = false; r.href = "#boards";
  r.innerHTML = `🎬 이어서 만들기 · <b>${esc(top.title || top.slug)}</b>${list.length > 1 ? ` 외 ${list.length - 1}개` : ""} →`;
  $("#bGrid").innerHTML = list.map((b) => {
    const d = b.done || {};
    const have = { table: true, motion: !!b.animatic, sketch: d.sketch > 0, image: d.image > 0, video: d.video > 0, final: !!b.final };
    const next = B_FLOW.find(([k]) => !have[k]);
    const nextTxt = !next ? "완성 — final.mp4 보기" : next[0] === "motion" ? "다음: 🎞 덩어리 모션 만들기" : next[0] === "sketch" ? "다음: 🎬 최종 영상 만들기 (아이콘 한 번)" : `진행 중: ${next[1]}`;
    const tabN = b.final ? 5 : B_TAB[b.stage] || 2;
    const href = `board.html?slug=${encodeURIComponent(b.slug)}${b.shotlist ? `&shots=${encodeURIComponent(b.shotlist)}` : ""}&tab=${tabN}`;
    return `<a class="bcard reveal" href="${href}">
      <div class="bthumb" style="--ar:${esc((b.aspect || "16:9").replace(":", " / "))}">${b.thumb ? `<img src="${esc(b.thumb)}?v=${encodeURIComponent(b.updated || "")}" alt="" loading="lazy">` : ""}
        ${b.animatic ? `<span class="tag">🎞 덩어리 모션</span>` : ""}</div>
      <div class="body"><h3>${esc(b.title || b.slug)}</h3>
        <div class="meta"><span>${b.scenes}장면 · ${b.seconds}초</span>${b.shotlist ? `<span>· 📸 샷리스트</span>` : ""}<span>· ${esc((b.updated || "").slice(5, 16).replace("T", " "))}</span></div>
        <div class="bsteps">${B_FLOW.map(([k, l]) => `<span class="${have[k] ? "on" : next && next[0] === k ? "now" : ""}">${have[k] ? "✓ " : ""}${l}</span>`).join("")}</div>
        <div class="bnext">${nextTxt} →</div></div></a>`;
  }).join("");
  observe();
}

function jobHtml(j) {
  const st = j.status || "queued";
  const idx = STEPS.indexOf(st);
  const cls = j.stale ? "stale" : st === "done" ? "done" : st === "failed" ? "failed" : "active";
  const kind = j.kind === "upload" ? "업로드" : j.kind === "render" ? "다시 렌더" : "쇼츠 제작";
  const title = `${kind}${j.variant ? ` v${j.variant.version}` : ""} · ${j.topic || "주제 자동 선정 중"}`;
  const vl = j.variant_labels ? `<div class="meta">${Object.values(j.variant_labels).map((x) => `<span class="chip v">${esc(x)}</span>`).join("")}</div>` : "";
  const sub = j.stale ? `에이전트가 '${esc(j.agent_status)}' 상태로 멈췄어요 — Paseo 앱에서 확인하세요`
    : `${LABEL[st] || st}${j.agent_id ? ` · Paseo ${esc(j.agent_id.slice(0, 7))}` : ""} · ${esc((j.updated || j.created || "").replace("T", " "))}`;
  const log = (j.log || []).slice(-1).map((l) => `<div class="s">${esc(l)}</div>`).join("");
  const link = st === "done" && j.slug ? `<a class="btn" href="short.html?slug=${encodeURIComponent(j.slug)}">보기</a>` : "";
  return `<div class="job ${cls}"><span class="pulse"></span>
    <div><div class="t">${esc(title)}</div><div class="s">${sub}</div>${vl}${log}
    <div class="steps-bar">${STEPS.slice(0, -1).map((_, i) => `<i class="${i <= idx ? "on" : ""}"></i>`).join("")}</div></div>${link}</div>`;
}

async function loadJobs() {
  if (!serverOk) { $("#makeHint").textContent = "서버 없이 열려 있어요 — start.bat 으로 실행하면 쇼츠 만들기가 켜집니다"; $("#btnMake").disabled = true; return; }
  const { jobs } = await api("api/jobs");
  const active = jobs.filter((j) => ACTIVE.has(j.status) && !j.stale);
  $("#jobs").innerHTML = active.map(jobHtml).join("");
  const running = active.some((j) => (j.kind || "make") === "make");
  $("#btnMake").classList.toggle("busy", running);
  $("#makeHint").textContent = running ? "Claude가 만드는 중이에요. 진행 상황이 아래에 실시간으로 보입니다." : "누르면 Paseo에서 Claude 에이전트가 시작됩니다 (힉스필드 생성 포함 20~40분)";
  const cur = active[0]?.status;
  document.querySelectorAll("#pipeline li").forEach((li) => li.classList.toggle("on", li.dataset.s === cur));
  const done = new Set(jobs.filter((j) => j.status === "done").map((j) => j.id));
  if (lastDone && [...done].some((id) => !lastDone.has(id))) { toast("작업이 끝났어요!"); loadShorts(); }
  lastDone = done;
  clearTimeout(loadJobs.t); loadJobs.t = setTimeout(() => loadJobs().catch(() => {}), active.length ? 4000 : 15000);
}

// ── 생성 버전: 다음 쇼츠의 주제 형식·영상 룩·자막·음악·목소리·클립 경로 ──
const V_KINDS = [["angle", "주제 형식"], ["look", "힉스필드 영상 룩"], ["motion", "자막 스타일"], ["music", "AI 음악"], ["voice", "목소리"], ["route", "힉스필드 클립"]];
let vCatalog = null, vNext = null;
const vPinned = {};

async function loadVariant() {
  const q = new URLSearchParams({ ...vPinned, ...(hModel ? { model: hModel } : {}) }).toString();
  let data;
  try { data = await api(`api/variants${q ? "?" + q : ""}`); } catch { $("#variant").hidden = true; return; }
  vCatalog = data.catalog; vNext = data.next;
  $("#vNum").textContent = `v${vNext.version}`;
  $("#vGrid").innerHTML = V_KINDS.map(([k, label], i) => {
    const opts = Object.entries(vCatalog[k]).map(([id, o]) => `<option value="${esc(id)}" ${id === vNext[k] ? "selected" : ""} title="${esc(o.desc || "")}">${esc(o.label)}</option>`).join("");
    const sw = k === "motion" ? `<span class="sw" style="background:${esc(vNext.accent)}"></span><span class="sw" style="background:${esc(vNext.accent2)}"></span>` : "";
    return `<label class="v-item ${vPinned[k] ? "pinned" : ""}" style="--i:${i}"><small>${sw}${label}${vPinned[k] ? " · 고정" : ""}</small>
      <select data-k="${k}" aria-label="${label}">${opts}</select></label>`;
  }).join("");
  document.querySelectorAll("#vGrid select").forEach((s) => s.addEventListener("change", () => { vPinned[s.dataset.k] = s.value; loadVariant(); }));
  renderCost();
}

// ── 힉스필드 모델 · 예상 비용 (data/higgs_models.json: 요금제 페이지 값 + CLI 견적) ──
let higgs = null, hModel = localStorage.getItem("higsmake.model") || null, autoScanned = false;
const fmt = (n) => (Math.round(n * 100) / 100).toLocaleString("ko-KR");
const ago = (iso) => { if (!iso) return "아직 안 잼"; const m = Math.round((Date.now() - new Date(iso)) / 60000); return m < 1 ? "방금" : m < 60 ? `${m}분 전` : m < 1440 ? `${Math.round(m / 60)}시간 전` : `${Math.round(m / 1440)}일 전`; };

async function loadHiggs() {
  try { higgs = await api("api/higgs"); } catch { $("#higgs").hidden = true; return; }
  const opts = higgs.options;
  if (!opts.some((o) => o.id === hModel)) {
    if (hModel) toast(`고른 모델(${hModel})이 지금 목록에 없어요 — 모델을 다시 골라 주세요`);
    hModel = hModel && !opts.length ? hModel : higgs.default;
  }
  $("#hModel").innerHTML = opts.map((o) => `<option value="${esc(o.id)}" ${o.id === hModel ? "selected" : ""}>${esc(o.label)} — ${fmt(o.credits)} 크레딧${o.sec !== 5 ? ` (${o.sec}초)` : ""}${o.source === "web" ? " · 요금제표" : ""}${o.id === higgs.default ? " · 기본" : ""}</option>`).join("");
  const a = higgs.account || {}, sc = higgs.scan || {};
  $("#hAcc").innerHTML = (a.ok || a.credits != null
    ? `힉스필드 계정 <b>${esc(a.plan || "?")}</b> 요금제 · 남은 크레딧 <b>${fmt(a.credits)}</b> <small>(${ago(a.checked)} 확인${a.last_error ? " · 최근 확인 실패" : ""})</small>`
    : `남은 크레딧을 아직 못 읽었어요${a.error ? ` — ${esc(a.error)}` : ""}`)
    + ` · 견적: CLI ${ago(higgs.scanned)}, 요금제표 ${esc(higgs.checked)}`
    + (sc.running ? ` · <b>다시 재는 중…</b> ${esc((sc.log || []).slice(-1)[0] || "")}` : "");
  $("#btnScan").disabled = !!sc.running;
  const mine = (a.plan || "").toLowerCase();
  $("#hPlans").innerHTML = `<table><tr><th>요금제</th><th>월 결제</th><th>연 결제(월)</th><th>크레딧/월</th><th></th></tr>${higgs.plans.map((p) => `<tr class="${p.id === mine ? "mine" : ""}"><td>${esc(p.label)}</td><td>$${p.monthly}</td><td>$${p.yearly}</td><td>${fmt(p.credits)}</td><td>${esc(p.note)}</td></tr>`).join("")}</table><p>${esc(higgs.plans_note)} <small>(higgsfield.ai/pricing · ${esc(higgs.checked)} 확인)</small></p>`;
  renderCost();
  clearTimeout(loadHiggs.t);
  if (sc.running) loadHiggs.t = setTimeout(loadHiggs, 5000);
  // 사이트를 열 때 6시간(못 읽었으면 30분) 넘게 지난 값이면 뒤에서 한 번 다시 잰다
  else if (!autoScanned && serverOk && (!a.checked || Date.now() - new Date(a.checked) > (a.ok ? 6 * 3600e3 : 30 * 60e3))) { autoScanned = true; scanHiggs(); }
}

function renderCost() {
  if (!higgs) return;
  const o = higgs.options.find((x) => x.id === hModel);
  if (!o) return;
  const budget = vNext?.clip_budget ?? 6, total = o.credits * budget;
  const left = higgs.account?.credits;
  const can = left != null ? Math.floor(left / o.credits) : null;
  const short = left != null && total > left;
  const won = higgs.plans.find((p) => p.id === "plus");
  const usd = won ? total * (won.monthly / won.credits) : null;
  $("#hCost").className = `h-cost${short ? " warn" : ""}`;
  $("#hCost").innerHTML = `<small>이번 편 예상 (클립 ${budget}개 × ${fmt(o.credits)})</small><b class="big">${fmt(total)} 크레딧</b>`
    + (left != null ? (short ? `남은 ${fmt(left)} 크레딧으론 <b>${can}개</b>만 — 나머지 장면은 모션그래픽` : `남은 ${fmt(left)} → 약 ${fmt(left - total)} · 이 모델로 ${can}클립 가능`) : "남은 크레딧 미확인")
    + (usd ? `<br><small>≈ US$${usd.toFixed(2)} (Plus 월 결제 단가 기준)</small>` : "");
}

async function scanHiggs() {
  try { await post("api/higgs/scan", {}); toast("힉스필드 견적을 다시 재요 (몇 분 걸릴 수 있어요)"); } catch (e) { toast(`다시 재기 실패: ${e.message}`); }
  loadHiggs();
}

$("#hModel").addEventListener("change", (e) => { hModel = e.target.value; localStorage.setItem("higsmake.model", hModel); renderCost(); loadVariant(); });
$("#btnScan").addEventListener("click", (e) => { ripple(e); scanHiggs(); });

async function make(force = false) {
  const btn = $("#btnMake"); btn.disabled = true;
  try {
    // 화면에 보이는 버전 그대로 보낸다 (서버가 버전 번호·시드는 다시 매김)
    const variant = { ...(vNext ? Object.fromEntries(V_KINDS.map(([k]) => [k, vNext[k]])) : {}), ...(hModel ? { model: hModel } : {}) };
    const job = await post("api/make", { topic: $("#topic").value.trim() || null, force, variant });
    const L = job.variant_labels || {};
    toast(`v${job.variant?.version ?? ""} 시작 · ${L.model || ""} · ${L.look || ""} · 예상 ${job.variant?.est_credits ?? "?"} 크레딧`);
    for (const k in vPinned) delete vPinned[k];
    loadVariant();
  } catch (e) {
    if (e.status === 409 && confirm("이미 만들고 있는 쇼츠가 있어요. 하나 더 시작할까요?")) return make(true);
    toast(`실패: ${e.message}`);
  } finally { btn.disabled = false; loadJobs().catch(() => {}); }
}

$("#btnMake").addEventListener("click", (e) => { ripple(e); make(); });
$("#btnRoll").addEventListener("click", (e) => { ripple(e); loadVariant(); });
$("#topic").addEventListener("keydown", (e) => { if (e.key === "Enter") make(); });
(async () => { loadBoards(); await loadShorts(); loadHiggs(); loadVariant(); loadJobs().catch((e) => ($("#makeHint").textContent = `상태 확인 실패: ${e.message}`)); })();
