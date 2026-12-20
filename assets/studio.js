// 믹스 스튜디오 — 폼 · 업로드 · makelong 강사 · 진행 상황 · 완성된 믹스
const F = $("#mixForm");
const BATCH = [...crypto.getRandomValues(new Uint8Array(6))].map((b) => b.toString(16).padStart(2, "0")).join("");
const uploads = { presenter: [], template: [], materials: [] }; // {name, kind, use?, note?, status}
let opts = null, higgs = null, styleId = "auto", presenter = null, ptab = "none", serverOk = false, lastDone = null;

// ── 형식 · 길이 · 탭 ──
const fmt = () => F.format.value;
F.addEventListener("input", (e) => {
  if (e.target.name === "seconds") $("#secOut").textContent = `${e.target.value}초`;
  if (e.target.name === "minutes") $("#minOut").textContent = `${e.target.value}분`;
  if (e.target.name === "script") { const n = e.target.value.replace(/[\s.,!?…~"'“”‘’()·-]/g, "").length; $("#scriptLen").textContent = n ? `${n}자 · 약 ${Math.round(n / 5.5)}초` : ""; }
  if (e.target.name === "format") { $("#lenShort").hidden = fmt() !== "short"; $("#lenLong").hidden = fmt() !== "long"; renderModes(); }
  if (["clip_budget", "model", "seconds", "minutes"].includes(e.target.name)) renderCost();
});
document.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll("[data-tab]").forEach((x) => x.classList.toggle("on", x === b));
  document.querySelectorAll("[data-pane]").forEach((p) => (p.hidden = p.dataset.pane !== b.dataset.tab));
}));
document.querySelectorAll("[data-ptab]").forEach((b) => b.addEventListener("click", () => {
  ptab = b.dataset.ptab;
  document.querySelectorAll("[data-ptab]").forEach((x) => x.classList.toggle("on", x === b));
  document.querySelectorAll("[data-ppane]").forEach((p) => (p.hidden = p.dataset.ppane !== ptab));
}));

// ── 크레딧 모드 ──
let mode = "balance";
function renderModes() {
  if (!opts) return;
  const long = fmt() === "long";
  $("#modes").innerHTML = Object.entries(opts.credit_modes).map(([k, label]) => {
    const n = opts.mode_clips[k];
    return `<label class="mode ${k === mode ? "on" : ""}"><input type="radio" name="credit_mode" value="${k}" ${k === mode ? "checked" : ""}>
      <b>${esc(label.split(" (")[0])}</b><small>${n ? `AI 컷 ${n}개 안팎${long ? " · 롱폼은 분당" : ""}` : "AI 컷 0 · 크레딧 0"}</small></label>`;
  }).join("");
}
$("#modes").addEventListener("change", (e) => {
  mode = e.target.value; F.clip_budget.value = opts.mode_clips[mode]; F.clip_budget.disabled = mode === "motion_only";
  renderModes(); renderCost();
});

function renderCost() {
  if (!higgs) return;
  const o = higgs.options.find((x) => x.id === F.model.value);
  const n = mode === "motion_only" ? 0 : +F.clip_budget.value || 0;
  const per = o ? o.credits : 0, total = per * n, bal = higgs.account?.credits;
  const can = per && bal != null ? Math.floor(bal / per) : null;
  $("#mCost").innerHTML = n === 0 ? `<b>크레딧 0</b> · 전부 HyperFrames 모션그래픽 (후크는 시네마틱 스타일로)` :
    `최대 <b>${n}컷 × ${per} = ${+total.toFixed(2)} 크레딧</b>` +
    (bal != null ? ` · 남은 크레딧 <b>${bal}</b> (${higgs.account.plan || ""}) → 지금 <b>${can}컷</b>까지 가능${can < n ? ` <span class="warn">— 모자라면 후크·마지막 장면부터 만들고 나머지는 모션으로 대체</span>` : ""}` : " · 남은 크레딧 모름 (연예 쇼츠 화면의 🔄 다시 재기)");
}

// ── 스타일 59개 ──
function swatches(cs) { return cs.map((c) => `<i style="background:${esc(c)}"></i>`).join(""); }
function renderStyles() {
  const q = $("#styleSearch").value.trim().toLowerCase(), onlyAi = $("#onlyAi").checked;
  const match = (s) => (!onlyAi || s.ai === "◎") && (!q || `${s.n} ${s.id} ${s.name} ${s.topics} ${s.look}`.toLowerCase().includes(q));
  const auto = `<label class="style auto ${styleId === "auto" ? "on" : ""}"><input type="radio" name="style" value="auto" ${styleId === "auto" ? "checked" : ""}>
    <span class="sw">✨</span><b>자동 추천</b><small>대본을 보고 Claude 가 어울리는 스타일을 골라요</small></label>`;
  $("#styles").innerHTML = auto + opts.styles.groups.map((g) => {
    const items = g.styles.filter(match);
    return items.length ? `<div class="sgroup">${esc(g.group)}</div>` + items.map((s) =>
      `<label class="style ${styleId === s.id ? "on" : ""}" title="${esc(s.look)} · 글꼴 ${esc(s.fonts)}"><input type="radio" name="style" value="${esc(s.id)}" ${styleId === s.id ? "checked" : ""}>
        <span class="sw">${swatches(s.colors)}</span><b>${s.n}. ${esc(s.name)}</b><small>${esc(s.topics)}</small><em class="ai" title="AI 실사와 잇기">${esc(s.ai)}</em></label>`).join("") : "";
  }).join("");
}
$("#styles").addEventListener("change", (e) => { styleId = e.target.value; document.querySelectorAll(".style").forEach((l) => l.classList.toggle("on", l.querySelector("input").checked)); });
$("#styleSearch").addEventListener("input", renderStyles);
$("#onlyAi").addEventListener("change", renderStyles);

// ── makelong 강사 ──
async function loadCast() {
  try {
    const { candidates } = await api("api/makelong/cast");
    $("#cast").innerHTML = candidates.length ? candidates.map((c, i) =>
      `<button type="button" class="pcard" data-i="${i}" aria-pressed="false">
        <span class="pimg">${c.anim_url ? `<video src="${esc(c.anim_url)}" poster="${esc(c.img)}" muted loop playsinline></video>` : ""}<img src="${esc(c.img)}" alt="" loading="lazy"></span>
        <b>${esc(c.label)}</b>${c.anim ? `<small>🎬 움직이는 강사</small>` : c.poses ? `<small>포즈 ${c.poses.length}개</small>` : ""}</button>`).join("")
      : `<div class="hint">makelong 에 만든 강사가 없어요. makelong(8773)의 「AI 강사 고르기」나 「인물 사진으로 강사 만들기」에서 먼저 만들어 주세요.</div>`;
    $("#cast").onclick = (e) => {
      const b = e.target.closest(".pcard"); if (!b) return;
      const c = candidates[+b.dataset.i];
      presenter = presenter && presenter._i === +b.dataset.i ? null : { ...c, _i: +b.dataset.i };
      document.querySelectorAll(".pcard").forEach((x) => x.setAttribute("aria-pressed", String(presenter?._i === +x.dataset.i)));
    };
    $("#cast").addEventListener("mouseover", (e) => e.target.closest(".pcard")?.querySelector("video")?.play().catch(() => {}));
  } catch { $("#cast").innerHTML = `<div class="hint">makelong 강사를 읽지 못했어요</div>`; }
}

// ── 업로드 ──
const FILE_LIST = { presenter: "#presenterFiles", template: "#templateFiles", materials: "#materialFiles" };
let pickTarget = "materials";
document.querySelectorAll("[data-pick]").forEach((b) => b.addEventListener("click", () => {
  pickTarget = b.dataset.pick;
  $("#filePick").accept = pickTarget === "presenter" ? "image/*" : "";
  $("#filePick").click();
}));
$("#filePick").addEventListener("change", (e) => { addFiles(pickTarget, e.target.files); e.target.value = ""; });
document.querySelectorAll("[data-drop]").forEach((d) => {
  d.addEventListener("dragover", (e) => { e.preventDefault(); d.classList.add("over"); });
  d.addEventListener("dragleave", () => d.classList.remove("over"));
  d.addEventListener("drop", (e) => { e.preventDefault(); d.classList.remove("over"); addFiles(d.dataset.drop, e.dataTransfer.files); });
});

async function addFiles(target, files) {
  for (const f of files) {
    if (target === "presenter" && uploads.presenter.length >= 3) { toast("강사 사진은 3장까지"); break; }
    const item = { name: f.name, size: f.size, status: "올리는 중…", use: "auto", note: "" };
    uploads[target].push(item); renderFiles(target);
    try {
      const r = await fetch(`api/mix/upload?batch=${BATCH}&name=${encodeURIComponent(f.name)}`, {
        method: "POST", headers: { "Content-Type": "application/octet-stream", "X-Higsmake-Upload": "1" }, body: f });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.error || r.statusText);
      Object.assign(item, { name: d.name, kind: d.kind, status: "ok" });
    } catch (err) { item.status = `실패: ${err.message}`; }
    renderFiles(target);
  }
}
function renderFiles(target) {
  const list = uploads[target];
  $(FILE_LIST[target]).innerHTML = list.map((x, i) => `<div class="file ${x.status === "ok" ? "" : "pending"}">
    <span class="fn">${esc(x.name)} <small>${(x.size / 1e6).toFixed(1)}MB · ${x.status === "ok" ? esc(x.kind) : esc(x.status)}</small></span>
    ${target === "materials" ? `<select data-use="${i}" aria-label="쓰임">${Object.entries(opts.uses).map(([k, v]) => `<option value="${k}" ${x.use === k ? "selected" : ""}>${esc(v)}</option>`).join("")}</select>
      <input data-note="${i}" value="${esc(x.note)}" placeholder="메모" maxlength="200">` : ""}
    <button type="button" class="x" data-del="${i}" aria-label="빼기">✕</button></div>`).join("");
}
Object.entries(FILE_LIST).forEach(([target, sel]) => {
  $(sel).addEventListener("click", (e) => { if (e.target.dataset.del != null) { uploads[target].splice(+e.target.dataset.del, 1); renderFiles(target); } });
  $(sel).addEventListener("change", (e) => { if (e.target.dataset.use != null) uploads[target][+e.target.dataset.use].use = e.target.value; });
  $(sel).addEventListener("input", (e) => { if (e.target.dataset.note != null) uploads[target][+e.target.dataset.note].note = e.target.value; });
});

// ── 참고 링크 ──
function addRef(v = "") {
  if ($("#refs").children.length >= 6) return toast("참고 링크는 6개까지");
  const row = document.createElement("div"); row.className = "ref";
  row.innerHTML = `<input type="url" placeholder="https://youtu.be/…" value="${esc(v)}"><button type="button" class="x" aria-label="빼기">✕</button>`;
  row.querySelector(".x").onclick = () => row.remove();
  $("#refs").appendChild(row);
}
$("#addRef").addEventListener("click", () => addRef());

// ── 보내기 ──
function payload() {
  const ok = (t) => uploads[t].filter((x) => x.status === "ok");
  const tabScript = $("[data-tab=script]").classList.contains("on");
  let p = null;
  if (ptab === "makelong" && presenter) p = presenter.src === "cast" ? { src: "cast", set: presenter.set, id: presenter.id, label: presenter.label } : { src: "presenter", slug: presenter.slug, label: presenter.label };
  if (ptab === "upload") p = { src: "upload", files: ok("presenter").map((x) => x.name), consent: F.consent.checked };
  const tpl = { url: F.tpl_url.value.trim(), files: ok("template").map((x) => x.name), aspects: [...document.querySelectorAll("[name=aspect]:checked")].map((x) => x.value),
    strength: F.tpl_strength.value, note: F.tpl_note.value };
  return {
    format: fmt(), seconds: +F.seconds.value, minutes: +F.minutes.value,
    topic: tabScript ? "" : F.topic.value.trim(), script: tabScript ? F.script.value : "", note: F.note.value,
    credit_mode: mode, clip_budget: mode === "motion_only" ? 0 : +F.clip_budget.value, model: F.model.value,
    style_id: styleId, style_custom: F.style_custom.value,
    voice: F.voice.value, voice_engine: F.voice_engine.value, music: F.no_music.checked ? "none" : "synth", music_preset: F.music_preset.value,
    presenter: p, template: tpl.url || tpl.files.length ? tpl : null,
    refs: [...document.querySelectorAll("#refs input")].map((i) => i.value.trim()).filter(Boolean),
    materials: ok("materials").map(({ name, use, note }) => ({ name, use, note })),
    capcut: F.capcut.checked, batch: BATCH,
  };
}
F.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (Object.values(uploads).flat().some((x) => x.status === "올리는 중…")) return toast("파일을 올리는 중이에요 — 끝나면 다시 눌러 주세요");
  const btn = $("#btnMix"); btn.disabled = true;
  try {
    const j = await post("api/mix/make", payload());
    toast("시작했어요! Paseo 에서 Claude 가 만들고 있어요");
    $("#mixJobs").insertAdjacentHTML("afterbegin", jobHtml(j));
    loadJobs();
  } catch (err) {
    if (err.status === 409 && confirm(`${err.message}\n그래도 하나 더 시작할까요?`)) {
      try { await post("api/mix/make", { ...payload(), force: true }); toast("시작했어요"); loadJobs(); } catch (e2) { toast(e2.message); }
    } else toast(err.message);
  } finally { btn.disabled = false; }
});

// ── 진행 상황 ──
const KIND = { mix: "믹스 제작", capcut: "캡컷 편집 연결", "mix-render": "다시 합치기" };
function jobHtml(j) {
  const st = j.status || "queued", idx = STEPS.indexOf(st);
  const cls = j.stale ? "stale" : st === "done" ? "done" : st === "failed" ? "failed" : "active";
  const sub = j.stale ? `에이전트가 '${esc(j.agent_status)}' 상태로 멈췄어요 — Paseo 앱에서 확인하세요`
    : `${LABEL[st] || st}${j.agent_id ? ` · Paseo ${esc(j.agent_id.slice(0, 7))}` : ""} · ${esc((j.updated || j.created || "").replace("T", " "))}`;
  const log = (j.log || []).slice(-1).map((l) => `<div class="s">${esc(l)}</div>`).join("");
  return `<div class="job ${cls}"><span class="pulse"></span><div><div class="t">${esc(KIND[j.kind] || j.kind)} · ${esc(j.topic || j.slug || "")}</div>
    <div class="s">${sub}</div>${log}<div class="steps-bar">${STEPS.slice(0, -1).map((_, i) => `<i class="${i <= idx ? "on" : ""}"></i>`).join("")}</div></div>
    ${st === "done" && j.slug ? `<a class="btn" href="#mix-${esc(j.slug)}">보기</a>` : ""}</div>`;
}
async function loadJobs() {
  const { jobs } = await api("api/jobs");
  const mine = jobs.filter((j) => KIND[j.kind]);
  const active = mine.filter((j) => ACTIVE.has(j.status) && !j.stale);
  const recent = mine.filter((j) => !active.includes(j)).slice(0, 3);
  $("#mixJobs").innerHTML = active.concat(recent).map(jobHtml).join("");
  $("#btnMix").classList.toggle("busy", active.some((j) => j.kind === "mix"));
  $("#mixHint").textContent = active.length ? "Claude 가 만드는 중이에요 — 진행 상황이 아래에 보여요 (숏폼 20~40분 · 롱폼은 더 걸려요)"
    : "누르면 Paseo 에서 Claude 에이전트가 시작돼요 (그코 AI 영상 믹스 스킬 + HyperFrames)";
  const done = new Set(mine.filter((j) => j.status === "done").map((j) => j.id));
  if (lastDone && [...done].some((id) => !lastDone.has(id))) { toast("작업이 끝났어요!"); loadMixes(); }
  lastDone = done;
  clearTimeout(loadJobs.t); loadJobs.t = setTimeout(() => loadJobs().catch(() => {}), active.length ? 4000 : 15000);
}

// ── 완성된 믹스 ──
async function loadMixes() {
  const { mixes } = await api("api/mixes");
  $("#mixCount").textContent = mixes.length ? `${mixes.length}편` : "";
  $("#mixGrid").innerHTML = mixes.length ? mixes.map((m) => {
    const v = m.final_sub || m.final, wide = m.aspect === "16:9";
    return `<article class="mix ${wide ? "wide" : ""}" id="mix-${esc(m.slug)}">
      <div class="mthumb">${v ? `<video src="${esc(v)}" poster="${esc(m.thumb || "")}" controls preload="none" playsinline></video>` : `<div class="ph">${esc(m.status || "만드는 중")}</div>`}</div>
      <div class="body"><b>${esc(m.title)}</b>
        <div class="meta"><span class="chip">${wide ? "롱폼 16:9" : "숏폼 9:16"}</span>${m.seconds ? `<span class="chip">${Math.round(m.seconds)}초</span>` : ""}
          ${m.style ? `<span class="chip">${esc(m.style)}</span>` : ""}<span class="chip">AI 컷 ${m.ai_cuts}</span></div>
        <div class="acts">
          ${m.final ? `<a class="btn" href="${esc(m.final)}" download>⬇ 자막 없음</a>` : ""}${m.final_sub ? `<a class="btn" href="${esc(m.final_sub)}" download>⬇ 자막</a>` : ""}
          ${m.capcut_zip ? `<a class="btn" href="${esc(m.capcut_zip)}" download>📦 캡컷 묶음</a>` : ""}
          <button type="button" class="btn hot" data-capcut="${esc(m.slug)}">🎬 캡컷으로 편집</button>
          ${m.capcut_url ? `<a class="btn" href="${esc(m.capcut_url)}" target="_blank" rel="noopener">캡컷 프로젝트 ↗</a>` : ""}
          <button type="button" class="btn ghost" data-reassemble="${esc(m.slug)}">🔁 다시 합치기</button>
        </div></div></article>`;
  }).join("") : `<div class="hint">아직 만든 믹스가 없어요. 위에서 「🎛 믹스 만들기」를 눌러 보세요.</div>`;
}
$("#mixGrid").addEventListener("click", async (e) => {
  const c = e.target.closest("[data-capcut]"), r = e.target.closest("[data-reassemble]");
  try {
    if (c) { await post("api/mix/capcut", { slug: c.dataset.capcut }); toast("ego 브라우저에서 캡컷을 여는 중이에요"); loadJobs(); }
    if (r) { await post("api/mix/assemble", { slug: r.dataset.reassemble }); toast("다시 합치는 중이에요"); loadJobs(); }
  } catch (err) { toast(err.message); }
});

// ── 시작 ──
(async function init() {
  try {
    [opts, higgs] = await Promise.all([api("api/mix/options"), api("api/higgs")]);
    serverOk = true;
  } catch {
    $("#mixHint").textContent = "서버 없이 열려 있어요 — start.bat 으로 실행하면 믹스 만들기가 켜집니다"; $("#btnMix").disabled = true; return;
  }
  renderModes(); renderStyles();
  $("#aspects").innerHTML = Object.entries(opts.template_aspects).map(([k, v]) =>
    `<label class="chk"><input type="checkbox" name="aspect" value="${k}" ${["structure", "pace", "captions", "look"].includes(k) ? "checked" : ""}> ${esc(v)}</label>`).join("");
  $("#mVoice").innerHTML = Object.entries(opts.voices).map(([k, v]) => `<option value="${k}" ${k === "calm_m" ? "selected" : ""}>${esc(v)}</option>`).join("");
  $("#mMusic").innerHTML = Object.entries(opts.musics).map(([k, v]) => `<option value="${k}" ${k === "ambient" ? "selected" : ""}>${esc(v)} (직접 합성)</option>`).join("");
  const saved = localStorage.getItem("higsmake.model");
  $("#mModel").innerHTML = higgs.options.map((o) => `<option value="${esc(o.id)}" ${o.id === (saved || higgs.default) ? "selected" : ""}>${esc(o.label)} — ${o.credits} 크레딧/컷</option>`).join("");
  $("#mModel").addEventListener("change", (e) => localStorage.setItem("higsmake.model", e.target.value));
  addRef();
  renderCost();
  loadCast(); loadMixes(); loadJobs().catch(() => {});
})();
