// 장면 보드 — 장면 글 → 장면표 → 화면 고치기 → 밑그림 → 장면 이미지 → 영상
let B = null;          // 지금 보드 (board.json)
let OPT = null;        // /api/board/options
let dirty = false;     // ② 에서 고친 뒤 저장 안 함
const STEP_TAB = { table: 1, edit: 2, motion: 3, sketch: 3, image: 4, video: 5, done: 5 };
const STEP_INFO = {
  sketch: { tab: 3, stage: "sketch", label: "덩어리 밑그림", btn: "▶ 힉스필드 밑그림 도구로 만들기", per: 2 },
  image: { tab: 4, stage: "image", label: "장면 이미지", btn: "▶ Nano Banana 3 로 만들기", per: 2 },
  video: { tab: 5, stage: "video", label: "장면 영상", btn: "▶ 영상 만들기", per: 10 },
};
const qs = new URLSearchParams(location.search);

function tab(n) {
  n = String(n);
  document.querySelectorAll("#tabs [role=tab]").forEach((b) => b.setAttribute("aria-selected", b.dataset.tab === n));
  document.querySelectorAll(".tab").forEach((p) => (p.hidden = p.dataset.panel !== n));
  syncUrl(n);
  if (n === "2") renderEdit();
  if (n === "1") renderShotLink();
  $("#bJobs").hidden = n === "0";
}

function syncUrl(n) {
  n = n ?? document.querySelector("#tabs [aria-selected=true]")?.dataset.tab ?? "0";
  const p = new URLSearchParams();
  if (B) p.set("slug", B.slug);
  if (S) p.set("shots", S.slug);
  p.set("tab", n);
  history.replaceState(null, "", `?${p}`);
}

function fileUrl(f, at) { return f ? `${f}?v=${encodeURIComponent(at || "")}` : ""; }

function tableHTML(b) {
  return `<table class="stbl"><thead><tr><th>#</th><th>시간</th><th>화면</th><th>소리</th><th>카메라 구도</th></tr></thead><tbody>${
    b.scenes.map((s) => `<tr><td>${s.n}</td><td class="t">${s.start}–${s.end}초<br><small>${s.dur}초</small></td>
      <td>${esc(s.visual)}</td><td>${esc(s.sound)}</td><td>${esc(s.camera)}</td></tr>`).join("")}</tbody></table>
    <p class="hint">${b.scenes.length}장면 · 전체 ${b.seconds}초 · ${esc(b.aspect)}</p>`;
}

function render() {
  if (!B) { $("#table1").innerHTML = ""; $("#act1").hidden = true; return; }
  $("#table1").innerHTML = tableHTML(B);
  $("#act1").hidden = false;
  ["#text", "#title", "#style"].forEach((id) => { const k = id.slice(1); $(id).value = k === "text" ? (B.source_text || "") : (B[k] || ""); });
  $("#aspect").value = B.aspect;
  renderEdit(); renderGrid("sketch"); renderGrid("image"); renderGrid("video"); renderCredit(); renderFinal(); renderMotion();
  $("#vModel").value = B.video_model || OPT.default_video_model; vNote();
  renderShotLink(); loadFree();
}

function renderEdit() {
  if (!B || dirty) return;
  $("#table2").innerHTML = `<table class="stbl edit"><thead><tr><th>#</th><th>시작–끝(초)</th><th>화면</th><th>소리</th><th>카메라 구도</th></tr></thead><tbody>${
    B.scenes.map((s) => `<tr data-n="${s.n}"><td>${s.n}<div class="src" title="장면 글">${esc(s.text)}</div></td>
      <td class="t"><input type="number" step="0.5" min="0" data-k="start" value="${s.start}" aria-label="장면 ${s.n} 시작">
        <input type="number" step="0.5" min="0" data-k="end" value="${s.end}" aria-label="장면 ${s.n} 끝"></td>
      <td><textarea data-k="visual" rows="4" aria-label="장면 ${s.n} 화면">${esc(s.visual)}</textarea></td>
      <td><textarea data-k="sound" rows="3" aria-label="장면 ${s.n} 소리">${esc(s.sound)}</textarea></td>
      <td><textarea data-k="camera" rows="3" aria-label="장면 ${s.n} 카메라">${esc(s.camera)}</textarea></td></tr>`).join("")}</tbody></table>`;
  $("#table2").oninput = () => (dirty = true);
}

async function save(extra = {}) {
  const scenes = [...document.querySelectorAll("#table2 tr[data-n]")].map((tr) => {
    const o = { n: +tr.dataset.n };
    tr.querySelectorAll("[data-k]").forEach((el) => (o[el.dataset.k] = el.type === "number" ? +el.value : el.value));
    return o;
  });
  B = await post("/api/board/save", { slug: B.slug, scenes, ...extra });
  dirty = false; render(); toast("저장했어요");
}

function thumb(stage, s) {
  const r = s[stage];
  if (!r || !r.file) {
    if (stage === "sketch" && s.blockout) return `<img src="${fileUrl(s.blockout, B.updated)}" alt="장면 ${s.n} 참고 그림" class="ghost"><span class="tag">참고 그림</span>`;
    if (stage === "image" && s.sketch && s.sketch.file) return `<img src="${fileUrl(s.sketch.file, s.sketch.at)}" alt="장면 ${s.n} 밑그림" class="ghost"><span class="tag">밑그림</span>`;
    if (stage === "video" && s.image && s.image.file) return `<img src="${fileUrl(s.image.file, s.image.at)}" alt="장면 ${s.n} 이미지" class="ghost"><span class="tag">이미지</span>`;
    return `<div class="empty">아직 없음</div>`;
  }
  if (stage === "video") return `<video src="${fileUrl(r.file, r.at)}" controls muted playsinline preload="metadata"></video>`;
  return `<img src="${fileUrl(r.file, r.at)}" alt="장면 ${s.n} ${STEP_INFO[stage].label}">`;
}

function renderGrid(stage) {
  const g = $(`#grid${STEP_INFO[stage].tab}`);
  const ratio = (B.aspect || "9:16").replace(":", " / ");
  g.innerHTML = B.scenes.map((s) => `<figure class="sc" style="--ar:${ratio}">
      <div class="pic">${thumb(stage, s)}</div>
      <figcaption><b>${s.n}</b> · ${s.start}–${s.end}초 · ${esc(s.camera)}<br><small>${esc(s.visual).slice(0, 90)}</small>
        <label class="btn mini up">⬆ 직접 넣기<input type="file" hidden accept="${stage === "video" ? "video/mp4,video/quicktime,video/webm" : "image/png,image/jpeg,image/webp"}" data-stage="${stage}" data-n="${s.n}"></label>
      </figcaption></figure>`).join("");
}

function renderCredit() {
  document.querySelectorAll(".credit").forEach((el) => {
    const st = el.dataset.step, info = STEP_INFO[st], n = B.scenes.length;
    const done = B.scenes.filter((s) => s[info.stage] && s[info.stage].file).length;
    const keep = el.querySelector("input[type=number]")?.value;
    el.innerHTML = `<div class="c-row">
        <label><small>이번에 쓸 힉스필드 크레딧 한도</small><input type="number" min="1" max="2000" step="1" value="${keep || info.per * n}" aria-label="${info.label} 크레딧 한도"></label>
        <label class="ok"><input type="checkbox"> 힉스필드 크레딧 사용을 허락합니다 <small>(한도 안에서만 · 충전·구독·요금제 변경은 하지 않음)</small></label>
        <button class="btn primary go">${info.btn}</button>
      </div>
      <div class="hint">${done}/${n}장면 완료 · 장면을 고른 모델에서 한 번씩 만들고, 예상 크레딧이 한도를 넘으면 거기서 멈춰요. 이미 있는 장면도 다시 만들어요 — 일부만 바꾸려면 ⬆ 직접 넣기.</div>`;
    el.querySelector(".go").onclick = (e) => runStep(st, el, e);
  });
}

async function runStep(step, el, e) {
  ripple(e);
  const free = step === "video" && FREE && freeApp(makeApp());
  if (free) return freeStart(free);
  if (dirty) await save();
  const cap = +el.querySelector("input[type=number]").value;
  const confirm = el.querySelector("input[type=checkbox]").checked;
  if (!confirm) return toast("「크레딧 사용을 허락합니다」에 체크해 주세요");
  const body = { slug: B.slug, credit_cap: cap, confirm };
  if (step === "video") body.model = $("#vModel").value;
  try { await post(`/api/board/${step}`, body); toast(`${STEP_INFO[step].label} 작업을 시작했어요 — 아래 진행 상황`); loadJobs(); }
  catch (err) {
    if (err.status === 409 && window.confirm(`${err.message}\n그래도 새로 시작할까요?`)) {
      await post(`/api/board/${step}`, { ...body, force: true }); loadJobs();
    } else toast(err.message);
  }
}

// ③ 덩어리 모션 + 🎬 최종 영상 아이콘
const FLOW = [["table", "장면표"], ["edit", "화면 고치기"], ["motion", "덩어리 모션"], ["sketch", "밑그림"], ["image", "장면 이미지"], ["video", "영상"], ["done", "final.mp4"]];
function renderSteps() {
  const have = { table: true, edit: true, motion: !!(B.animatic && B.animatic.file),
    sketch: B.scenes.some((s) => s.sketch && s.sketch.file), image: B.scenes.some((s) => s.image && s.image.file),
    video: B.scenes.some((s) => s.video && s.video.file), done: !!B.final };
  const now = FLOW.find(([k]) => !have[k])?.[0];
  $("#steps3").innerHTML = FLOW.map(([k, l], i) => `<span class="${have[k] ? "done" : k === now ? "now" : ""}">${have[k] ? "✓" : i + 1} ${l}</span>`).join("")
    + (now && now !== "motion" ? `<span class="now">다음 → ${now === "sketch" ? "🎬 아이콘" : FLOW.find(([k]) => k === now)[1]}</span>` : "");
}

const okKey = () => `higsmake.finalOk.${B.slug}`;
function renderMotion() {
  renderSteps();
  const a = B.animatic;
  $("#motion").innerHTML = a && a.file ? `<video src="${fileUrl(a.file, a.at)}" controls playsinline preload="metadata"></video>
    <p class="hint">덩어리 모션 ${a.draft ? "(빠른 확인용) " : ""}· ${esc((a.at || "").slice(5, 16).replace("T", " "))} · ${a.via === "animatic.py" ? "장면 맞춤 3D 덩어리" : "덩어리 그림 이어 붙이기"} · <a href="${a.file}" download>⬇ 받기</a></p>`
    : `<p class="hint">아직 덩어리 모션이 없어요 — 🎞 버튼을 눌러 주세요.</p>`;
  $("#fModel").innerHTML = OPT.video_models.map((m) => `<option value="${m.id}">${esc(m.label)}${m.id === OPT.default_video_model ? " — 기본" : ""}</option>`).join("");
  $("#fModel").value = B.video_model || OPT.default_video_model;
  const n = B.scenes.length;
  $("#fCap").value = localStorage.getItem(okKey() + ".cap") || (STEP_INFO.sketch.per + STEP_INFO.image.per + STEP_INFO.video.per) * n;
  $("#fOk").checked = localStorage.getItem(okKey()) === "1";
  const ready = B.scenes.some((s) => s.blockout);
  $("#btnFinal").disabled = !ready;
  $("#btnFinal").title = ready ? "힉스필드 밑그림 → 장면 이미지 → 영상 → 이어 붙이기를 한 번에 (크레딧)" : "먼저 덩어리 모션을 만들어 주세요";
  if (FREE && ready) renderFinalButton(makeApp());
}

async function runMotion(draft, e) {
  ripple(e);
  if (dirty) await save();
  try { await post("/api/board/animatic", { slug: B.slug, draft }); toast(draft ? "빠른 덩어리 모션을 만드는 중" : "덩어리 모션을 만드는 중 — 몇 분 걸려요 (아래 진행 상황)"); loadJobs(); }
  catch (err) { toast(err.message); }
}

async function runFinal(e) {
  ripple(e);
  const free = FREE && freeApp(makeApp());
  if (free) return freeStart(free); // 🆓 앱을 골랐으면 힉스필드 크레딧을 묻지 않고 그 앱의 무료 몫으로
  if (dirty) await save();
  const cap = +$("#fCap").value, ok = $("#fOk").checked;
  if (!ok) return toast("처음 한 번은 「크레딧 사용을 허락합니다」에 체크해 주세요 — 이 보드에서 기억해요");
  localStorage.setItem(okKey(), "1"); localStorage.setItem(okKey() + ".cap", String(cap));
  const body = { slug: B.slug, credit_cap: cap, confirm: true, model: $("#fModel").value };
  try { await post("/api/board/final", body); toast("🎬 최종 영상 작업을 시작했어요 — 아래 진행 상황 · 끝나면 ⑤ 탭에 final.mp4"); loadJobs(); }
  catch (err) {
    if (err.status === 409 && window.confirm(`${err.message}\n그래도 새로 시작할까요?`)) { await post("/api/board/final", { ...body, force: true }); loadJobs(); }
    else toast(err.message);
  }
}

function vNote() {
  const m = OPT.video_models.find((x) => x.id === $("#vModel").value);
  $("#vNote").textContent = m ? `${m.label} — ${m.note} · 클립 ${m.min}~${m.max}초${m.sound ? " · 소리 포함" : " · 소리 없음(소리 칸은 편집에서)"}` : "";
}

function renderFinal() {
  $("#final").innerHTML = B.final ? `<h3>완성 영상</h3><video class="fin" src="${fileUrl(B.final, B.updated)}" controls playsinline></video>
    <p><a class="btn" href="${B.final}" download>⬇ final.mp4 받기</a></p>` : "";
}

async function upload(inp) {
  const f = inp.files[0]; if (!f) return;
  try {
    const r = await fetch(`/api/board/file?slug=${B.slug}&stage=${inp.dataset.stage}&scene=${inp.dataset.n}&name=${encodeURIComponent(f.name)}`, { method: "PUT", body: f });
    const d = await r.json(); if (!r.ok) throw new Error(d.error || r.statusText);
    toast(`장면 ${inp.dataset.n}에 넣었어요`); await openBoard(B.slug, false);
  } catch (err) { toast(err.message); }
}

async function loadList() {
  const { boards } = await api("/api/boards");
  $("#pick").innerHTML = `<option value="">+ 새 보드</option>` + boards.map((b) => `<option value="${b.slug}">${esc(b.title || b.slug)} · ${b.scenes}장면 · ${b.stage}</option>`).join("");
  if (B) $("#pick").value = B.slug;
}

async function openBoard(slug, move = true) {
  B = await api(`/api/board?slug=${encodeURIComponent(slug)}`);
  if (B.shotlist && (!S || S.slug !== B.shotlist) && !sDirty) await openShots(B.shotlist).catch(() => {});
  dirty = false; render();
  if (move) tab(qs.get("tab") && qs.get("slug") === slug ? qs.get("tab") : STEP_TAB[B.stage] || 2);
  $("#pick").value = slug;
}

let lastJobs = "";
async function loadJobs() {
  if (!B) { $("#jobs").innerHTML = ""; return; }
  try {
    const { jobs } = await api("/api/jobs");
    const mine = jobs.filter((j) => j.slug === B.slug && String(j.kind || "").startsWith("board")).slice(0, 6);
    const html = mine.map((j) => {
      const st = j.stale ? "stale" : j.status;
      const log = (j.log || []).slice(-1)[0] || "";
      return `<div class="job ${st}"><span class="pulse"></span><div><div class="t">${esc(j.kind.replace("board-", ""))} · ${LABEL[j.status] || j.status}${j.stale ? " (에이전트 멈춤)" : ""}</div>
        <div class="s">${esc(log)}</div></div><small class="s">${esc((j.updated || j.created || "").slice(5, 16))}</small></div>`;
    }).join("") || `<p class="hint">아직 작업이 없어요.</p>`;
    if (html !== lastJobs) {
      const wasActive = /class="job (queued|topic|scripting|visuals|rendering)/.test(lastJobs);
      lastJobs = html; $("#jobs").innerHTML = html;
      if (wasActive) openBoard(B.slug, false); // 작업이 진행되면 그림·표를 새로
    }
  } catch { /* 서버가 잠깐 꺼져도 다음에 */ }
}

async function init() {
  OPT = await api("/api/board/options");
  $("#vModel").innerHTML = OPT.video_models.map((m) => `<option value="${m.id}">${esc(m.label)}${m.id === OPT.default_video_model ? " — 기본" : ""}</option>`).join("");
  $("#imgModel").textContent = OPT.image_model;
  $("#vModel").onchange = () => { vNote(); if (B && FREE) renderFree(); if (B) post("/api/board/save", { slug: B.slug, video_model: $("#vModel").value }).then((b) => (B = b)); };
  document.querySelectorAll("#tabs [role=tab]").forEach((b) => (b.onclick = () => {
    if (!B && !["0", "1"].includes(b.dataset.tab)) return toast("먼저 장면표를 만들어 주세요");
    tab(b.dataset.tab);
  }));
  document.querySelectorAll("[data-go]").forEach((b) => (b.onclick = async () => { if (dirty) await save(); tab(b.dataset.go); }));
  $("#btnGo3").onclick = async () => { await save({ stage: B.stage === "edit" || B.stage === "table" ? "motion" : B.stage }); tab(3); };
  $("#btnSave").onclick = () => save().catch((e) => toast(e.message));
  $("#btnNew").onclick = async (e) => {
    ripple(e);
    const text = $("#text").value.trim();
    if (!text) return toast("장면을 적어 주세요");
    try {
      B = await post("/api/board/new", { text, title: $("#title").value, seconds: +$("#seconds").value || null, aspect: $("#aspect").value, style: $("#style").value, shotlist: S ? S.slug : null });
      dirty = false; render(); await loadList(); syncUrl("1");
      toast(`${B.scenes.length}장면 장면표를 만들었어요`);
    } catch (err) { toast(err.message); }
  };
  $("#btnRefine").onclick = async () => {
    try { await post("/api/board/refine", { slug: B.slug }); toast("Claude가 장면표를 다듬는 중 — 끝나면 표가 바뀌어요"); loadJobs(); }
    catch (err) { toast(err.message); }
  };
  $("#btnMotion").onclick = (e) => runMotion(false, e);
  $("#btnMotionDraft").onclick = (e) => runMotion(true, e);
  $("#btnFinal").onclick = (e) => runFinal(e);
  $("#fOk").onchange = () => { if (!$("#fOk").checked) localStorage.removeItem(okKey()); };
  $("#btnBlock").onclick = async () => { await post("/api/board/blockout", { slug: B.slug }); toast("참고 그림을 만드는 중"); setTimeout(() => openBoard(B.slug, false), 2500); };
  $("#btnJoin").onclick = async () => {
    try { await post("/api/board/join", { slug: B.slug }); toast("이어 붙이는 중"); loadJobs(); setTimeout(() => openBoard(B.slug, false), 6000); }
    catch (err) { toast(err.message); }
  };
  $("#pick").onchange = () => { if ($("#pick").value) openBoard($("#pick").value); else { B = null; render(); tab(0); $("#text").value = ""; } };
  document.addEventListener("change", (e) => { if (e.target.matches(".sc input[type=file]")) upload(e.target); });
  await initShots();
  await loadList();
  // 보드를 열지 않았으면 ⓪ 샷리스트부터 (대본 전에 먼저)
  // 보드를 고르지 않고 들어오면 가장 최근 보드를 이어서 연다 (?new=1 이면 새로)
  const latest = !qs.get("new") && ($("#pick").options[1] || {}).value;
  if (qs.get("slug")) await openBoard(qs.get("slug")).catch(() => tab(0));
  else if (latest) { await openBoard(latest, false).catch(() => {}); tab(qs.get("tab") || STEP_TAB[B?.stage] || 2); }
  else tab(qs.get("tab") === "1" ? 1 : 0);
  loadJobs(); setInterval(loadJobs, 5000);
}
init();
