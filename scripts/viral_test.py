# -*- coding: utf-8 -*-
"""터진 쇼츠 응용 시험편을 돕는 도구예요. (2026-11-29 사용자 부탁, 규칙은 rules/daily/viral-test.md)
매일 실행(Claude)이 씁니다. 읽기만 해요(look 은 그림 한 장을 만들어요).

  python3 scripts/viral_test.py cands [날짜]           오늘 아침 볼 후보: 기계 점수 45점·제목 꼴·댓글·첫마디·전개 받아쓰기
  python3 scripts/viral_test.py look 영상id [/tmp/v.jpg]  썸네일·장면(앞부분 장면 묶음이 있으면 그것까지)을 한 장으로 → Read 로 열어 보기
  python3 scripts/viral_test.py dup "음식" ["다른 이름" …] [--date 날짜]
                                                      만든 것(60일, history.py)과 만들 예정인 것(후보 창고·소재 설계도·고칠 요청·
                                                      미리 넣은 설계도·지난 시험편)에서 겹치는 것을 찾아요
  python3 scripts/viral_test.py check 날짜            그날 시험편을 만들었거나 안 만든 까닭을 적었는지(today_rules.py --check 가 불러요)
  python3 scripts/viral_test.py perf                  올린 시험편의 1·3·7일 조회수·반응·채널 중앙값 대비 배수(기록에 result 로 적어요)

기록은 ideas/viral_tests.json 의 days[날짜] 에 매일 실행이 적어요(고른 것·점수·분석·만들었는지·까닭).
"""
import json
import re
import subprocess
import sys
import urllib.request
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, read_json, today_kst  # noqa: E402

PACK = ROOT / "state" / "viral_pack.json"
LOG = ROOT / "ideas" / "viral_tests.json"
FILE = "20-viral"


def latest(day):
    """오늘 아침에 볼 묶음: 오늘 날짜보다 앞선 가장 최근 것(없으면 yt_viral 만)."""
    pack = read_json(PACK, {}) or {}
    viral = (read_json(ROOT / "state" / "yt_viral.json", {}) or {}).get("days") or {}
    when = max([d for d in set(pack) | set(viral) if d <= day] or [None], key=lambda x: x or "")  # today_rules.py viral_picks 와 같게
    if not when:
        return None, {}
    items = pack.get(when) or {}
    if not items:  # 묶음이 없으면 yt_viral 의 숫자만이라도
        sys.path.insert(0, str(ROOT / "scripts"))
        from viral_pack import auto_score
        for r in (viral.get(when) or {}).get("picks", []) + (viral.get(when) or {}).get("leaders", []):
            items[r["id"]] = {**r, "auto": auto_score(r), "thumbs": {"vertical": f"https://i.ytimg.com/vi/{r['id']}/oardefault.jpg",
                              "frames": [f"https://i.ytimg.com/vi/{r['id']}/hq{i}.jpg" for i in (1, 2, 3)]}, "video": {"skipped": "묶음 없음"}}
    return when, items


def used_ids():
    """지난 시험편·내레이션 쇼츠(inspired)에 이미 쓴 영상 id."""
    out = {}
    for d, day in ((read_json(LOG, {}) or {}).get("days") or {}).items():
        for c in day.get("looked", []) + ([day["pick"]] if day.get("pick") else []):
            if isinstance(c, dict) and c.get("id"):
                out[c["id"]] = f"시험편 기록 {d}"
    for p in (ROOT / "videos").glob("*/*.json"):
        try:
            ins = json.loads(p.read_text(encoding="utf-8")).get("inspired") or {}
        except ValueError:
            continue
        if ins.get("id"):
            out[ins["id"]] = f"{p.parent.name}/{p.stem}"
    return out


def cands(day):
    when, items = latest(day)
    if not items:
        print("터진 쇼츠 묶음이 없어요(state/viral_pack.json·state/yt_viral.json). 오늘은 시험편을 쉬고 까닭을 적어요.")
        return
    used = used_ids()
    log = (read_json(LOG, {}) or {}).get("days") or {}
    pack = read_json(PACK, {}) or {}
    for d in sorted(log)[-2:]:  # 어제 시간이 모자라 넘긴 후보 (rules/daily/viral-test.md "시간이 모자랄 때")
        c = log[d].get("carry") or {}
        old = (pack.get(c.get("pack")) or {}).get(c.get("id")) or {}
        if d < day and c.get("id") and c["id"] not in used and old.get("hours", 0) + 24 * (date.fromisoformat(day) - date.fromisoformat(c.get("pack") or d)).days <= 96:
            print(f"■ 넘겨받은 후보 ({d} 기록): {c['id']} {c.get('title', '')} — 먼저 본다. 그날 기록의 분석을 이어 쓴다.")
    print(f"터진 쇼츠 후보 ({when} 수집, 기계 점수 45점 = 배수 25 + 규모 10 + 최신성 10. 나머지 55점은 직접 매겨요)")
    for vid, it in sorted(items.items(), key=lambda x: -x[1]["auto"]["sum"]):
        a, v = it["auto"], it.get("video") or {}
        print(f"\n■ {vid}  {a['sum']}점 (배수 {a['rise']}·규모 {a['size']}·최신 {a['fresh']}) — {it['multiple']}배 {it['views']:,}회, "
              f"평소 {it['median']:,} · {it['hours']}시간 전 · [{it.get('query')}]" + (f"  ⚠ 이미 씀: {used[vid]}" if vid in used else ""))
        print(f"  제목: {it['title']}  |  {it['channel']}" + (f" · 꼴: {', '.join(it.get('formulas') or [])}" if it.get("formulas") else ""))
        if it.get("likes") is not None:
            print(f"  좋아요 {it['likes']:,} · 댓글 {it.get('comments') or 0:,}")
        if it.get("desc"):
            print(f"  설명: {it['desc'][:160]}")
        if isinstance(it.get("top_comments"), list) and it["top_comments"]:
            print("  댓글: " + " / ".join(f"{c['t'][:50]}({c['like']})" for c in it["top_comments"][:4]))
        if v.get("said"):
            print(f"  첫 3초: {v.get('opening') or '(말 없음)'}")
            print("  전개: " + " · ".join(f"{s['s']}s {s['t'][:28]}" for s in v["said"][:14]))
        print("  그림: " + ("앞부분 장면 묶음 있음" if v.get("sheet") or v.get("sheet_local") else
                          f"썸네일·장면 3장만 ({v.get('error') or v.get('skipped') or v.get('sheet_error') or '영상 못 받음'})")
              + f" → python3 scripts/viral_test.py look {vid}")
        ok, why = enough(it)
        print(f"  분석 자료: {'충분' if ok else '부족'} — {why}")
    print(f"\n후보 {len(items)}개를 모두 점수 매겨 가장 높은 것을 고른다(위 3개만 보지 않는다). 분석 자료가 '부족'인 후보는 look 으로도 "
          "장면·받아쓰기를 못 얻으면 만들지 않는다(rules/daily/viral-test.md).")


def enough(it):
    """분석 자료가 넉넉한지 (2026-11-29 사용자: 자료가 부족하면 무리하게 만들지 않기).
    앞부분 장면 묶음이나 받아쓰기 가운데 하나는 있어야 첫 3초·전개를 실제로 보고 분석할 수 있어요.
    이 컴퓨터가 꺼져 있어 못 채운 날은 썸네일·장면 3장·글뿐이라 '부족'이에요."""
    v = it.get("video") or {}
    have = [n for n, k in (("장면 묶음", v.get("sheet") or v.get("sheet_local")), ("받아쓰기", v.get("said"))) if k]
    if have:
        return True, "·".join(have) + " 있음"
    return False, "장면 묶음·받아쓰기가 없어요(이 컴퓨터의 예약 작업이 못 채움). 썸네일·제목·댓글만으로는 첫 3초·전개를 분석할 수 없어요"


def perf(day):
    """올린 시험편의 성과 (2026-11-29 사용자: 올린 시험편의 조회수·반응을 추적해 다음 제작에 반영).
    ideas/viral_tests.json 의 pick 마다 그 설계도의 yt_title 과 가장 닮은 우리 쇼츠를 state/yt_stats.json 에서 찾아
    올린 뒤 1·3·7일 조회수, 좋아요·댓글, 같은 기간 우리 채널 쇼츠 중앙값 대비 배수를 days[날짜].result 에 적어요."""
    import difflib
    import statistics
    stats = read_json(ROOT / "state" / "yt_stats.json", {}) or {}
    days = stats.get("days") or {}
    if not days:
        print("state/yt_stats.json 이 비어 있어요.")
        return
    data = read_json(LOG, {}) or {}
    log = data.get("days") or {}
    snaps = sorted(days)
    curve = {}  # 영상 → {올린 뒤 며칠: 조회수}
    for s in snaps:
        for vid, v in days[s]["videos"].items():
            age = (date.fromisoformat(s) - date.fromisoformat(v["at"][:10])).days
            curve.setdefault(vid, {})[age] = v
    last = days[snaps[-1]]["videos"]
    out = []
    for d in sorted(log):
        pick = log[d].get("pick") or {}
        f = ROOT / (pick.get("file") or f"videos/{d}/{FILE}.json")
        if not pick or not f.exists():
            continue
        spec = json.loads(f.read_text(encoding="utf-8"))
        want = re.sub(r"\s", "", str(spec.get("yt_title") or spec.get("title") or ""))
        best, vid = 0.0, None
        for k, v in last.items():
            if abs((date.fromisoformat(v["at"][:10]) - date.fromisoformat(d)).days) > 5:
                continue
            r = difflib.SequenceMatcher(None, want, re.sub(r"\s", "", v["t"])).ratio()
            if r > best:
                best, vid = r, k
        if best < 0.45:
            out.append(f"{d} {pick.get('topic', '')}: 아직 유튜브에 안 올렸거나 제목이 많이 달라 못 찾았어요")
            continue
        c = curve[vid]
        res = {"video": vid, "title": last[vid]["t"], "views": last[vid]["v"], "likes": last[vid]["l"], "comments": last[vid]["c"]}
        for n in (1, 3, 7):
            if n in c:
                peers = [cv[n]["v"] for k, cv in curve.items() if k != vid and n in cv]
                med = statistics.median(peers) if peers else 0
                res[f"d{n}"] = c[n]["v"]
                res[f"x{n}"] = round(c[n]["v"] / med, 2) if med else None
        log[d]["pick"]["result"] = res
        xs = " · ".join(f"{n}일 {res[f'd{n}']:,}회({res.get(f'x{n}')}배)" for n in (1, 3, 7) if f"d{n}" in res)
        out.append(f"{d} {pick.get('topic', '')}: 지금 {res['views']:,}회 · 좋아요 {res['likes']} · 댓글 {res['comments']} | {xs or '아직 하루 안 됨'} "
                   "(배 = 같은 날수 우리 쇼츠 중앙값 대비)")
    if out:
        from common import write_json
        write_json(LOG, data)
    print("\n".join(out) or "올린 시험편이 아직 없어요.")
    print("→ 1배를 넘은 시험편의 주제·썸네일·첫마디·전개를 그날 기록 learned 에 적고, 같은 결과가 두 번 나오면 viral-test.md '배운 것'과 "
          "PROMPT.md '성장 기록'에 옮긴다. 1배 밑이면 무엇이 달랐는지(첫 3초·제목·사진)를 적는다.")


def fetch(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        return urllib.request.urlopen(req, timeout=30).read()
    except Exception:
        return None


def look(vid, out, day):
    from PIL import Image, ImageDraw
    _, items = latest(day)
    it = items.get(vid) or {"thumbs": {"vertical": f"https://i.ytimg.com/vi/{vid}/oardefault.jpg",
                                       "frames": [f"https://i.ytimg.com/vi/{vid}/hq{i}.jpg" for i in (1, 2, 3)]}, "video": {}}
    v = it.get("video") or {}
    sheet = None
    vault = ROOT.parent / "jecheol-photos"  # 매일 실행에서 함께 받아지는 비공개 보관함
    if v.get("sheet") and (vault / v["sheet"]).exists():
        sheet = Image.open(vault / v["sheet"]).convert("RGB")
    elif v.get("sheet_local") and (ROOT / v["sheet_local"]).exists():
        sheet = Image.open(ROOT / v["sheet_local"]).convert("RGB")
    if sheet is None:  # 앞부분 장면이 없으면 이 컴퓨터(또는 클라우드)에서 한 번 더 받아 봐요
        try:
            import viral_pack
            got = viral_pack.grab(vid, int(v.get("sec") or 60))
            if got.get("sheet_file"):
                sheet = Image.open(got["sheet_file"]).convert("RGB")
            if got.get("said"):
                print("받아쓰기: " + " · ".join(f"{s['s']}s {s['t']}" for s in got["said"][:30]))
            elif got.get("error"):
                print(f"영상은 못 받았어요: {got['error']}")
        except Exception as e:
            print(f"영상은 못 받았어요: {e}")
    tiles = []
    urls = [("썸네일", it["thumbs"]["vertical"])] + ([] if sheet else [(f"{p}% 장면", u) for p, u in zip((25, 50, 75), it["thumbs"]["frames"])])
    for name, url in urls:
        b = fetch(url)
        if b:
            im = Image.open(BytesIO(b)).convert("RGB")
            if im.width > im.height:  # hq1~3 은 가로 그림 가운데에 세로 화면이 있어요
                w = int(im.height * 9 / 16)
                im = im.crop(((im.width - w) // 2, 0, (im.width + w) // 2, im.height))
            tiles.append((name, im))
    h = sheet.height if sheet else 640  # 장면 묶음이 있으면 썸네일을 그 옆에 같은 높이로
    row = [(n, im.resize((int(im.width * h / im.height), h))) for n, im in tiles]
    width = sum(im.width for _, im in row) + (sheet.width if sheet else 0) or 400
    canvas = Image.new("RGB", (width, h + 24), "white")
    d, x = ImageDraw.Draw(canvas), 0
    for n, im in row:
        canvas.paste(im, (x, 24))
        d.text((x + 4, 4), {"썸네일": "thumbnail"}.get(n, n.replace("% 장면", "% frame")), fill="black")
        x += im.width
    if sheet:
        canvas.paste(sheet, (x, 24))
    canvas.save(out, quality=80)
    print(f"{out} 를 Read 로 열어 보세요. " + ("(왼쪽: 썸네일, 오른쪽: 앞 0~3초와 전개)" if sheet else "(앞부분 장면은 없어요. 썸네일·장면 3장과 글로 분석해요)"))


def norm(s):
    return re.sub(r"\s+", "", str(s or "")).lower()


def dup(names, day):
    hits = []
    keys = [norm(n) for n in names if norm(n)]

    def has(obj):
        t = norm(json.dumps(obj, ensure_ascii=False))
        return [k for k in keys if k in t]

    # 1. 만든 것 (history.py, 60일)
    import history
    lines = history.compare([history.unit("후보", day, "후보", " ".join(names), " ".join(names), " ".join(names), [], False)],
                            history.load_history(date.fromisoformat(day)))
    # 1-1. 이름이 그대로 들어간 지난 것 (history.py 는 낱말 하나로는 잘 안 잡아요: '불닭' 11-24·11-28 을 놓침)
    lo = (date.fromisoformat(day) - timedelta(days=60)).isoformat()
    made = []
    for pattern in ("videos/*/*.json", "items/*/*.json"):
        for p in sorted(ROOT.glob(pattern)):
            if lo <= p.parent.name < day:
                x = read_json(p, {}) or {}
                if has({k: x.get(k) for k in ("title", "subject", "headline", "yt_keyword", "yt_title", "summary", "thumb", "cover")}) or has(x.get("scenes") or x.get("lines") or x.get("cards") or []):
                    made.append(f"  {p.parent.name}/{p.stem} 「{str(x.get('title') or x.get('headline') or x.get('subject') or '').replace(chr(10), ' ')[:40]}」")
    for p in sorted((ROOT / "blog").glob("*.json")):
        x = read_json(p, {}) or {}
        if lo <= str(x.get("date", p.stem[:10])) < day and has([x.get("title"), x.get("subject"), x.get("keyword")]):
            made.append(f"  blog/{p.stem} 「{x.get('title', '')[:40]}」")
    lines = made + [l for l in lines if l.strip() not in {m.strip() for m in made}]
    # 2. 만들 예정인 것
    ideas = read_json(ROOT / "ideas" / "shorts.json", {}) or {}
    for x in ideas.get("items", []):
        if not x.get("used") and has(x):
            hits.append(f"후보 창고 ideas/shorts.json: {x.get('id')} 「{str(x.get('head', '')).replace(chr(10), ' ')}」")
    for x in (read_json(ROOT / "calendar.json", {}) or {}).get("candidates", []):
        if not x.get("used") and has(x.get("subject")):
            hits.append(f"(참고) 소재 달력 calendar.json: {x.get('subject')} — 아직 안 씀")
    for p in sorted((ROOT / "plans").glob("*.json")) if (ROOT / "plans").exists() else []:
        plan = read_json(p, {}) or {}
        if plan.get("status") not in ("made", "dropped") and has(plan):
            hits.append(f"소재 설계도 plans/{p.name} ({plan.get('status')})")
    scr = read_json(ROOT / "ideas" / "scraps.json", {}) or {}
    for x in scr.get("scraps", scr.get("items", [])) if isinstance(scr, dict) else []:
        if x.get("status") not in ("made", "dropped") and has(x):
            hits.append(f"사진 소재 ideas/scraps.json: {x.get('id')} ({x.get('status')})")
    for p in sorted((ROOT / "requests").glob("fix-*.json")):
        r = read_json(p, {}) or {}
        if r.get("status") == "open" and has(r):
            hits.append(f"고칠 요청 requests/{p.name}")
    for p in sorted((ROOT / "videos").glob("*/*.json")):
        if p.parent.name >= day and has(read_json(p, {})):
            hits.append(f"미리 넣었거나 오늘 쓴 설계도 videos/{p.parent.name}/{p.name}")
    for d, x in ((read_json(LOG, {}) or {}).get("days") or {}).items():
        if d != day and has(x.get("pick") or {}):
            hits.append(f"지난 시험편 기록 {d}: {(x.get('pick') or {}).get('topic')}")
    print("만든 것(60일):")
    print("\n".join(lines) if lines else "  겹치는 지난 콘텐츠가 없어요.")
    print("만들 예정인 것:")
    print("\n".join("  " + h for h in hits) if hits else "  겹치는 것이 없어요.")
    strong = [h for h in hits if not h.startswith("(참고)")] or made or any("반복 의심" in l for l in lines)
    print("판정: " + ("겹침 — 다른 각도(새 숫자·새 나라·새 물음)가 분명하지 않으면 다음 후보로" if strong else "겹침 없음"))
    return 1 if strong else 0


def check(day):
    """시험편을 만들었거나(videos/날짜/20-viral.json), 안 만든 까닭을 적었는지(ideas/viral_tests.json)."""
    _, items = latest(day)
    if not items:
        return None
    rec = ((read_json(LOG, {}) or {}).get("days") or {}).get(day) or {}
    made = (ROOT / "videos" / day / f"{FILE}.json").exists()
    if made and not rec.get("pick"):
        return f"참고: {FILE}.json 은 있는데 ideas/viral_tests.json 의 {day} 기록(pick·분석·점수)이 없어요. 적어 주세요."
    if made:
        vid = ((json.loads((ROOT / "videos" / day / f"{FILE}.json").read_text(encoding="utf-8")).get("inspired")) or {}).get("id")
        if vid in items and not enough(items[vid])[0] and not rec.get("look_ok"):
            return (f"꼭 고쳐 주세요: 시험편의 원본({vid})은 분석 자료(장면 묶음·받아쓰기)가 없어요. look 으로 장면을 얻었으면 그날 기록에 "
                    "\"look_ok\": true 를 적고, 못 얻었으면 이 시험편을 빼고 skip 에 '분석 자료 부족'을 적어 주세요.")
    if not made and not rec.get("skip"):
        return (f"참고: 터진 쇼츠 후보 {len(items)}개가 있었는데 시험편({FILE}.json)도, 안 만든 까닭(ideas/viral_tests.json 의 skip)도 없어요. "
                "rules/daily/viral-test.md 대로 하나를 고르거나 까닭을 적어 주세요.")
    return None


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return
    day = today_kst()
    if "--date" in a:
        i = a.index("--date")
        day = a[i + 1]
        a = a[:i] + a[i + 2:]
    if a[0] == "cands":
        cands(a[1] if len(a) > 1 else day)
    elif a[0] == "look":
        look(a[1], a[2] if len(a) > 2 else str(Path("/tmp") / f"viral-{a[1]}.jpg"), day)
    elif a[0] == "dup":
        sys.exit(dup(a[1:], day))
    elif a[0] == "check":
        msg = check(a[1] if len(a) > 1 else day)
        print(msg or "시험편 기록: 괜찮아요")
    elif a[0] == "perf":
        perf(day)


if __name__ == "__main__":
    main()
