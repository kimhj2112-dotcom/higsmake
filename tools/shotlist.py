"""샷리스트 — 대본(장면 글)을 쓰기 전에 등장인물 · 배경 · 소품의 참고 샷을 먼저 정한다.

  인물 👤 → 얼굴(정면 클로즈업) · 정면(전신) · 뒷면(전신)
  배경 🏞 → 전경(와이드) · 눈높이(미디엄) · 디테일
  소품 🧸 → 정면 · 45도 · 디테일(손에 든 크기)

샷마다 이미지 모델에 그대로 넣을 프롬프트를 만들어 두고, 만든(또는 받은) 참고 그림을 넣을 수 있다.
장면 보드는 이 샷리스트를 이어 받아, 장면마다 인물 옷 · 머리 · 장소 · 소품이 같게 이어지게 한다.

  python tools/shotlist.py new --title 제목 [--story "이야기 한두 줄"] [--style "공통 스타일"]
  python tools/shotlist.py show <slug>                         마크다운으로 보기
  python tools/shotlist.py add <slug> --kind character|place|prop --name 이름 [--desc 생김새]
  python tools/shotlist.py set <slug> --item c1 [--name ..] [--desc ..]
  python tools/shotlist.py shot <slug> --item c1 --shot face --prompt "..."   프롬프트를 직접 고치기
  python tools/shotlist.py place <slug> --item c1 --shot face --file 그림.png  참고 그림 넣기
  python tools/shotlist.py rm <slug> --item c1

저장: shotlists/<slug>/shotlist.json (참고 그림은 shotlists/<slug>/ref/ — PC에만)
"""
import argparse
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, read_json, write_json  # noqa: E402

SHOTLISTS = ROOT / "shotlists"
SLUG_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}-[a-z0-9-]+$")
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}
MAX_ITEMS = 40
MAX_SHOTS = 8

# 종류별 기본 샷 — (키, 이름, 프롬프트에 붙는 구도 설명)
KINDS = {
    "character": {"label": "인물", "icon": "👤", "prefix": "c", "shots": [
        ("face", "얼굴 (정면 클로즈업)", "얼굴 클로즈업, 정면, 눈높이, 무표정에 가까운 자연스러운 표정, 어깨 위까지"),
        ("front", "정면 (전신)", "전신 정면 샷, 똑바로 선 자세, 머리부터 발끝까지 모두 보이게, 옷과 신발이 잘 보이게"),
        ("back", "뒷면 (전신)", "전신 뒷모습 샷, 똑바로 선 자세, 머리 모양과 옷 뒷면이 잘 보이게"),
    ], "tail": "캐릭터 참고 시트용, 단색 밝은 회색 배경, 균일한 스튜디오 조명, 한 사람만, 글자·로고 없음"},
    "place": {"label": "배경", "icon": "🏞", "prefix": "p", "shots": [
        ("wide", "전경 (와이드)", "와이드 설정샷, 공간 전체가 보이게, 눈높이보다 약간 높은 앵글"),
        ("eye", "눈높이 (미디엄)", "사람 눈높이 미디엄 샷, 인물이 서 있을 자리 중심"),
        ("detail", "디테일", "공간의 특징이 되는 물건·질감 클로즈업"),
    ], "tail": "배경 참고용, 사람 없음, 글자·로고 없음"},
    "prop": {"label": "소품", "icon": "🧸", "prefix": "o", "shots": [
        ("front", "정면", "정면에서 본 제품 샷, 물건 전체가 보이게"),
        ("angle", "45도", "45도 위에서 본 샷, 입체감이 보이게"),
        ("detail", "디테일 · 크기", "손에 든 모습으로 크기 비교, 재질·무늬 클로즈업"),
    ], "tail": "소품 참고용, 단색 밝은 배경, 부드러운 그림자, 글자·로고 없음"},
}
LIMITS = {"name": 60, "desc": 600, "label": 40, "prompt": 1200}


def make_prompt(kind, name, desc, shot_phrase, style=""):
    k = KINDS[kind]
    bits = [f"{name}" + (f": {desc.strip().rstrip('.')}" if desc.strip() else ""), shot_phrase]
    if style.strip():
        bits.append(style.strip())
    bits.append(k["tail"])
    return ". ".join(b for b in bits if b) + "."


def new_shots(kind, name, desc, style=""):
    return [{"key": key, "label": label, "phrase": phrase, "prompt": make_prompt(kind, name, desc, phrase, style), "custom": False}
            for key, label, phrase in KINDS[kind]["shots"]]


def refresh_prompts(sl):
    """사람이 직접 고치지 않은(custom=False) 샷 프롬프트를 이름·생김새·스타일에 맞춰 다시 만든다."""
    for it in sl["items"]:
        for sh in it["shots"]:
            if not sh.get("custom"):
                sh["prompt"] = make_prompt(it["kind"], it["name"] or KINDS[it["kind"]]["label"], it.get("desc", ""),
                                           sh.get("phrase") or sh.get("label", ""), sl.get("style", ""))


# ── 저장 · 읽기 ─────────────────────────────────────────
def path_of(slug):
    if not SLUG_RE.match(slug or ""):
        raise ValueError(f"잘못된 샷리스트 이름: {slug}")
    return SHOTLISTS / slug


def load(slug):
    sl = read_json(path_of(slug) / "shotlist.json", None)
    if sl is None:
        raise ValueError(f"없는 샷리스트: {slug}")
    return sl


def save(sl):
    sl["updated"] = datetime.now().isoformat(timespec="seconds")
    sl["rev"] = int(sl.get("rev", 0)) + 1
    refresh_prompts(sl)
    write_json(path_of(sl["slug"]) / "shotlist.json", sl)
    rebuild_index()
    return sl


def rebuild_index():
    items = []
    for f in sorted(SHOTLISTS.glob("*/shotlist.json"), reverse=True):
        sl = read_json(f, {})
        if not sl.get("slug"):
            continue
        count = {k: sum(1 for it in sl.get("items", []) if it.get("kind") == k) for k in KINDS}
        items.append({"slug": sl["slug"], "title": sl.get("title"), "updated": sl.get("updated"), **count})
    write_json(SHOTLISTS / "index.json", {"shotlists": items})
    return items


def new_slug(title):
    s = re.sub(r"[^a-z0-9]+", "-", (title or "").lower()).strip("-")[:40]
    base = f"{datetime.now():%Y-%m-%d}-{s or 'shots'}"
    slug, k = base, 2
    while (SHOTLISTS / slug).exists():
        slug, k = f"{base}-{k}", k + 1
    return slug


def create(title="", story="", style=""):
    title = (title or "").strip()[:60] or "새 샷리스트"
    sl = {"slug": new_slug(title), "title": title, "story": (story or "").strip()[:4000], "style": (style or "").strip()[:200],
          "created": datetime.now().isoformat(timespec="seconds"), "rev": 0, "items": []}
    return save(sl)


def next_id(sl, kind):
    p = KINDS[kind]["prefix"]
    used = {it["id"] for it in sl["items"]}
    k = 1
    while f"{p}{k}" in used:
        k += 1
    return f"{p}{k}"


def add_item(sl, kind, name="", desc=""):
    if kind not in KINDS:
        raise ValueError(f"종류는 {', '.join(KINDS)} 중 하나")
    if len(sl["items"]) >= MAX_ITEMS:
        raise ValueError(f"한 샷리스트에 {MAX_ITEMS}개까지")
    name = (name or "").strip()[:LIMITS["name"]]
    desc = (desc or "").strip()[:LIMITS["desc"]]
    it = {"id": next_id(sl, kind), "kind": kind, "name": name, "desc": desc,
          "shots": new_shots(kind, name or KINDS[kind]["label"], desc, sl.get("style", ""))}
    sl["items"].append(it)
    return it


def find(sl, item_id, shot_key=None):
    it = next((x for x in sl["items"] if x["id"] == item_id), None)
    if not it:
        raise ValueError(f"없는 항목: {item_id}")
    if shot_key is None:
        return it, None
    sh = next((x for x in it["shots"] if x["key"] == shot_key), None)
    if not sh:
        raise ValueError(f"{item_id} 에 없는 샷: {shot_key}")
    return it, sh


def update(slug, patch):
    """화면에서 보낸 전체 값으로 바꾼다. patch = {"rev", "title", "story", "style", "items": [...]}
    rev 가 다르면(그새 Claude 가 채웠거나 다른 창에서 고침) 덮어쓰지 않는다."""
    sl = load(slug)
    if patch.get("rev") is not None and int(patch["rev"]) != int(sl.get("rev", 0)):
        raise ConflictError("그새 다른 곳에서 샷리스트가 바뀌었어요 — 새로 불러온 뒤 다시 고쳐 주세요")
    for k, lim in (("title", 60), ("story", 4000), ("style", 200)):
        if isinstance(patch.get(k), str):
            sl[k] = patch[k].strip()[:lim]
    if isinstance(patch.get("items"), list):
        old = {it["id"]: it for it in sl["items"]}
        items = []
        for p in patch["items"][:MAX_ITEMS]:
            if not isinstance(p, dict) or p.get("kind") not in KINDS:
                continue
            prev = old.get(p.get("id"))
            if prev and prev["kind"] != p["kind"]:
                prev = None
            it = prev or {"id": next_id({"items": items + list(old.values())}, p["kind"]), "kind": p["kind"], "shots": []}
            it["name"] = str(p.get("name") or "").strip()[:LIMITS["name"]]
            it["desc"] = str(p.get("desc") or "").strip()[:LIMITS["desc"]]
            prev_shots = {s["key"]: s for s in it.get("shots", [])}
            shots = []
            for ps in (p.get("shots") or [])[:MAX_SHOTS]:
                if not isinstance(ps, dict):
                    continue
                key = re.sub(r"[^a-z0-9_]", "", str(ps.get("key") or ""))[:20] or f"s{len(shots) + 1}"
                if any(s["key"] == key for s in shots):
                    continue
                sh = dict(prev_shots.get(key) or {"key": key, "phrase": ""})
                sh["label"] = str(ps.get("label") or sh.get("label") or key).strip()[:LIMITS["label"]]
                if key not in {t[0] for t in KINDS[p["kind"]]["shots"]}:
                    sh["phrase"] = sh["label"]  # 사용자가 더한 샷은 이름이 곧 구도 설명 (예: 옆모습)
                sh["custom"] = bool(ps.get("custom"))
                if sh["custom"]:
                    sh["prompt"] = str(ps.get("prompt") or "").strip()[:LIMITS["prompt"]]
                shots.append(sh)
            it["shots"] = shots
            items.append(it)
        sl["items"] = items
    return save(sl)


class ConflictError(ValueError):
    pass


def place(slug, item_id, shot_key, src, via="upload"):
    sl = load(slug)
    it, sh = find(sl, item_id, shot_key)
    src = Path(src)
    ext = src.suffix.lower()
    if ext not in IMAGE_EXT:
        raise ValueError("참고 그림은 png · jpg · webp")
    folder = path_of(slug) / "ref"
    folder.mkdir(parents=True, exist_ok=True)
    base = f"{item_id}-{shot_key}"
    for old in folder.glob(f"{base}.*"):
        old.unlink()
    dst = folder / f"{base}{'.jpg' if ext == '.jpeg' else ext}"
    shutil.copyfile(src, dst)
    sh["file"] = f"shotlists/{slug}/ref/{dst.name}"
    sh["via"] = via
    sh["at"] = datetime.now().isoformat(timespec="seconds")
    save(sl)
    return sh


def remove(slug, item_id):
    sl = load(slug)
    it, _ = find(sl, item_id)
    sl["items"].remove(it)
    return save(sl)


def to_md(sl, prompts=True):
    out = [f"# 샷리스트 — {sl.get('title') or sl['slug']}"]
    if sl.get("story"):
        out.append(f"\n이야기: {sl['story']}")
    if sl.get("style"):
        out.append(f"공통 스타일: {sl['style']}")
    for kind, k in KINDS.items():
        its = [it for it in sl["items"] if it["kind"] == kind]
        if not its:
            continue
        out.append(f"\n## {k['icon']} {k['label']}")
        for it in its:
            out.append(f"\n### {it['id']} · {it['name'] or '(이름 없음)'}")
            if it.get("desc"):
                out.append(it["desc"])
            for sh in it["shots"]:
                line = f"- **{sh['label']}**" + (" ✅ 참고 그림 있음" if sh.get("file") else "")
                if prompts:
                    line += f" — `{sh['prompt']}`"
                out.append(line)
    if not sl["items"]:
        out.append("\n(아직 비었음 — 👤 인물 · 🏞 배경 · 🧸 소품 버튼으로 추가)")
    return "\n".join(out)


def brief(sl):
    """장면 보드 지시서에 넣을 짧은 설정 (프롬프트 없이 이름 · 생김새만)."""
    lines = []
    for kind, k in KINDS.items():
        for it in (x for x in sl["items"] if x["kind"] == kind):
            refs = [sh["label"] for sh in it["shots"] if sh.get("file")]
            lines.append(f"- {k['label']} {it['id']} **{it['name'] or '(이름 없음)'}** — {it.get('desc') or '(생김새 미정)'}"
                         + (f" · 참고 그림: {', '.join(refs)} (`shotlists/{sl['slug']}/ref/`)" if refs else ""))
    return "\n".join(lines) or "(비어 있음)"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new"); p.add_argument("--title", default=""); p.add_argument("--story", default=""); p.add_argument("--style", default="")
    p = sub.add_parser("show"); p.add_argument("slug")
    p = sub.add_parser("add"); p.add_argument("slug"); p.add_argument("--kind", required=True, choices=list(KINDS))
    p.add_argument("--name", default=""); p.add_argument("--desc", default="")
    p = sub.add_parser("set"); p.add_argument("slug"); p.add_argument("--item", required=True)
    p.add_argument("--name"); p.add_argument("--desc")
    p = sub.add_parser("shot"); p.add_argument("slug"); p.add_argument("--item", required=True); p.add_argument("--shot", required=True)
    p.add_argument("--prompt", required=True)
    p = sub.add_parser("place"); p.add_argument("slug"); p.add_argument("--item", required=True); p.add_argument("--shot", required=True)
    p.add_argument("--file", required=True)
    p = sub.add_parser("rm"); p.add_argument("slug"); p.add_argument("--item", required=True)
    a = ap.parse_args()
    try:
        if a.cmd == "new":
            sl = create(a.title, a.story, a.style); print(sl["slug"])
        elif a.cmd == "show":
            print(to_md(load(a.slug)))
        elif a.cmd == "add":
            sl = load(a.slug); it = add_item(sl, a.kind, a.name, a.desc); save(sl); print(it["id"])
        elif a.cmd == "set":
            sl = load(a.slug); it, _ = find(sl, a.item)
            if a.name is not None:
                it["name"] = a.name.strip()[:LIMITS["name"]]
            if a.desc is not None:
                it["desc"] = a.desc.strip()[:LIMITS["desc"]]
            save(sl); print(f"{it['id']} 저장")
        elif a.cmd == "shot":
            sl = load(a.slug); _, sh = find(sl, a.item, a.shot)
            sh["prompt"], sh["custom"] = a.prompt.strip()[:LIMITS["prompt"]], True
            save(sl); print(f"{a.item}/{a.shot} 저장")
        elif a.cmd == "place":
            print(place(a.slug, a.item, a.shot, a.file, "cli"))
        elif a.cmd == "rm":
            remove(a.slug, a.item); print(f"{a.item} 지움")
    except ValueError as e:
        print(f"오류: {e}")
        sys.exit(2)
