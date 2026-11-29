# -*- coding: utf-8 -*-
"""오늘 읽을 규칙 파일을 골라 알려 줘요. 공통 규칙은 PROMPT.md, 나머지는 rules/ 에 있어요. (2026-10-19)

  python3 scripts/today_rules.py                 오늘(한국 시간) 읽을 파일
  python3 scripts/today_rules.py 2026-11-01      그날 읽을 파일
  python3 scripts/today_rules.py --show blog     파일 하나를 보여 줘요 (이름이나 경로)
  python3 scripts/today_rules.py --check 2026-10-19   그날 설계도에 보류 중인 칸이 들어갔는지, 내레이션 쇼츠가 빠지지 않았는지,
                                                      블로그 초안의 사진 검수가 비지 않았는지, 시험편(20-viral) 기록이 있는지 봐요

고르는 기준은 PROMPT.md 의 "만드는 영상" 표와 같아요. 요일, config.json 의 blog_days, myphotos/index.json 의 plan·side,
이번 달 videos/ 에 달마다 만드는 것이 있는지를 봐요. 읽기만 하고 아무것도 쓰지 않아요.
rules/_hold/ 는 보류 중인 규칙이라 어느 날에도 고르지 않아요.
"""
import argparse
import json
import sys
from datetime import date, datetime

from common import KST, ROOT, read_json

WEEK = "월화수목금토일"
# 처음에 읽을 파일 / 그 차례에 읽을 파일. 늦게 쓰는 것을 늦게 읽으면, 그 앞의 턴마다 그 글이 맥락에 실리지 않아요.
# trend.md 는 처음에 읽어요: 카드·저녁·발견형 제목의 "유행 음식 쇼츠 말투", 발견형·해외 트렌드의 근거·사진 규칙이 거기 있어요.
DAILY = [("rules/daily/cards.md", "카드 뉴스"), ("rules/daily/dinner.md", "저녁 추천"),
         ("rules/daily/shorts.md", "모든 쇼츠 공통"), ("rules/daily/voice.md", "내레이션 쇼츠"),
         ("rules/daily/trend.md", "트렌드 후보, 유행 음식 쇼츠 말투, 유행 근거·회사 사진 규칙")]
DAILY_LATER = [("rules/daily/items.md", "순서 4번, 소식 글을 쓰기 직전")]
MONTHLY_DAY1 = ("1-monthly", "5-world", "1-check", "1-sheet")
# 소급해 만들지 않는 달마다 영상 (달, 이름). 2026-10 해외 트렌드는 규칙이 10월 14일에 생겨 만들지 않는다
# (2026-10-19 사용자가 정함). 11월부터는 규칙대로 만든다.
SKIP_MONTHLY = {("2026-10", "9-abroad")}
# 보류 중인 칸 (2026-10-19 사용자가 보류함, rules/_hold/README.md). 설계도에 들어가면 안 돼요.
HELD_META = ("score", "total_checked", "total_with_guess", "target", "channel_ref")
HELD_TAGS = ("트렌드", "연구")


def made_this_month(day, name, morning=False):
    """이번 달 videos/ 에 그 영상이 있는지. 오늘 폴더도 봐요(새벽에 미리 만든 것을 또 만들지 않게).
    morning=True 면 그날 아침 상태(오늘 폴더 빼고)로 봐요. 지난 날을 시험할 때 써요."""
    month, today = day.strftime("%Y-%m"), day.isoformat()
    return any((d / f"{name}.json").exists() for d in (ROOT / "videos").glob(f"{month}-*")
               if d.name < today or (d.name == today and not morning))


def photos_today(day):
    items = read_json(ROOT / "myphotos" / "index.json", []) or []
    today = day.isoformat()
    return [x for x in items if (x.get("plan") == today or x.get("side") == today)
            and not x.get("used") and not x.get("deleted")]


def pick(day, morning=False):
    """(처음에 읽을 파일, 그 차례에 읽을 파일, 정했을 때 읽을 파일). 모두 (경로, 까닭) 목록이에요."""
    wd = WEEK[day.weekday()]
    now, later = list(DAILY), list(DAILY_LATER)
    maybe = [("rules/when/cards-collection.md", "카드를 모음 카드로 만들기로 정했을 때"),
             ("rules/when/steps.md", "그날 내레이션 대신 넘겨 보는 해설로 만들 때")]
    greeting = ("rules/when/greeting-open.md", "말 거는 한마디로 여는 영상을 만드는 날")
    if wd in "월수금토일":
        now.append(("rules/weekday/find.md", f"{wd}요일 발견형"))
    else:
        maybe.append(("rules/weekday/find.md", "큰 이슈가 있어 발견형을 더 만들 때"))
    if wd == "화":
        now.append(("rules/weekday/story.md", "화요일 맛의 이야기"))
    if wd == "목":
        now += [("rules/weekday/local.md", "목요일 지역의 먹거리"), greeting]
    if wd == "금":
        later.append(("rules/weekday/trend-friday.md", "금요일, 순서 5-1번에 8-trend 를 쓰기 직전"))
    blog_days = (read_json(ROOT / "config.json", {}) or {}).get("blog_days") or []
    if wd in blog_days:
        now.append(("rules/weekday/blog-topic.md", f"{wd}요일 블로그 초안의 쓰는 날·주제 (발견형과 같은 음식)"))
        later.append(("rules/weekday/blog.md", "순서 6번, 블로그 초안을 쓰기 직전"))
        if wd == "토":  # 토요일 글은 주제를 고를 때부터 필요해요 (blog-topic.md 의 요일표가 가리켜요)
            now.append(("rules/weekday/blog-saturday.md", "토요일 블로그 글: 고르는 것부터"))
    month = day.strftime("%Y-%m")
    missing = [n for n in MONTHLY_DAY1 if (month, n) not in SKIP_MONTHLY and not made_this_month(day, n, morning)]
    if missing:  # 이번 달에 이미 있는 것은 다시 만들지 않아요
        now.append(("rules/monthly/day1.md", ("매달 1일" if day.day == 1 else "밀린 것") + ". 오늘 만들 것: " + ", ".join(missing)))
        if greeting not in now:
            now.append(greeting)
    if day.day >= 2 and (month, "9-abroad") not in SKIP_MONTHLY and not made_this_month(day, "9-abroad", morning):
        now.append(("rules/monthly/day2.md", ("매달 2일" if day.day == 2 else "밀린 것") + ". 오늘 만들 것: 9-abroad"))
    if photos_today(day):
        now.append(("rules/when/myphotos.md", "사용자가 보낸 사진·동영상을 오늘 씀"))
    try:  # 사진으로 모은 트렌드 소재 (2026-11-23, scripts/scraps.py)
        import scraps
        fresh, plans = scraps.work_waiting()
    except Exception:
        fresh, plans = 0, []
    if fresh or plans:
        now.insert(0, ("rules/scrap.md", "사진 소재: " + ", ".join(
            ([f"새 사진 {fresh}장 읽기·조사"] if fresh else []) + ([f"버튼 누른 설계도 {', '.join(plans[:3])}"] if plans else []))
            + " — 순서 0-1, 오늘 치보다 먼저"))
    when, vp = viral_picks(day)
    if vp:  # 터진 쇼츠 응용 시험편 (2026-11-29, rules/daily/viral-test.md)
        now.append(("rules/daily/viral-test.md", f"터진 쇼츠 응용 시험편 20-viral ({when} 후보 {len(vp)}개, 주제는 10-voice 보다 먼저, 맞는 게 없으면 쉼)"))
    open_fix = [f.name for f in sorted((ROOT / "requests").glob("fix-*.json"))
                if json.loads(f.read_text(encoding="utf-8")).get("status") == "open"]
    if open_fix:  # 텔레그램 [고쳐서 다시] 요청 (2026-11-06, scripts/tg_actions.py)
        now.insert(0, ("rules/fix.md", f"고칠 요청 {len(open_fix)}건: {', '.join(open_fix[:3])} — 순서 0-0, 가장 먼저"))
    return now, later, maybe


def size(path):
    return len((ROOT / path).read_text(encoding="utf-8"))


def check(day):
    """그날 설계도에 보류 중인 칸이 있거나 내레이션 쇼츠가 빠졌으면 알려 줘요. 그러면 1 로 끝나요."""
    found = []
    for f in sorted((ROOT / "videos" / day.isoformat()).glob("*.json")):
        spec = json.loads(f.read_text(encoding="utf-8"))
        meta = spec.get("meta") or {}
        keys = [k for k in HELD_META if k in meta]
        keys += [f"others.{k}" for o in meta.get("others") or [] for k in HELD_META if k in o]
        tags = [c.get("tag") for c in spec.get("cards") or [] if c.get("tag") in HELD_TAGS]
        if keys or tags:
            found.append(f"{f.name}: " + ", ".join([f"meta 의 {k}" for k in dict.fromkeys(keys)] + [f"카드 tag '{t}'" for t in tags]))
    for line in found:
        print("  보류 중인 칸이에요. 지워 주세요: " + line)
    print(f"보류 칸 검사: {len(found)}개 파일" if found else "보류 칸 검사: 없음")
    # 내레이션 쇼츠는 매일 하나(10-voice 또는 11-steps). 10-23·10-24 매일 실행이 "시간이 모자라" 건너뛰어서 넣은 검사예요 (2026-10-24)
    folder = ROOT / "videos" / day.isoformat()
    # 2026-11-07: 카드 뉴스가 없는 날은 이 검사가 아예 안 돌아 내레이션·카드가 함께 빠졌어요. 그날 설계도가 하나라도 있으면 봐요
    made = any(folder.glob("*.json")) if folder.exists() else False
    missing = made and not any((folder / f).exists() for f in ("10-voice.json", "11-steps.json"))
    # 카드 뉴스: 그날 확인된 소식 글이 2개 넘게 있는데 카드가 없으면 만들어요. 사진이 모자라다는 까닭으로 소식을 빼지 않아요 (rules/daily/cards.md 2-1)
    items = list((ROOT / "items" / day.isoformat()).glob("*.json")) if (ROOT / "items" / day.isoformat()).exists() else []
    no_cards = len(items) >= 2 and not (folder / "2-news.json").exists()
    if no_cards:
        print(f"꼭 만들어 주세요: 오늘 소식 글이 {len(items)}개인데 2-news.json(카드 뉴스)이 없어요. 사진이 모자란 소식도 빼지 말고 "
              "PROMPT.md \"사진은 끝까지 찾는다\"(지자체 사진 게시판·보도자료·지난 회차·Unsplash·블로그 후보)로 찾아 넣어요. "
              "현장 사진이 확인 필요(공공누리 2유형 등)면 photo_candidates 로 보고하고 그 장은 대표 음식·식재료 사진(general, 음식 사진이라고 표기)으로 살려요. 대체 사진까지 없는 장만 photo_search 를 적어요.")
    if missing:
        print("꼭 만들어 주세요: 오늘 10-voice.json(내레이션 쇼츠)이 없어요. 지금 만든 뒤 끝내요. "
              "시간·턴이 모자란 것은 건너뛸 까닭이 아니에요(PROMPT.md \"만드는 영상\", rules/daily/voice.md). "
              "후보를 3개 넘게 확인했는데도 겹치지 않는 확인된 주제가 없을 때만 건너뛰고, 본 후보와 까닭을 마지막 보고에 적어요.")
    # 시스메이커 자료에서 가져온 세 가지를 실제로 썼는지 (2026-11-11). 막지는 않고 그 자리에서 채우게 해요
    #   inspired = 터진 쇼츠 소재(2번 yt-viral) · title_pick = 제목 판정(5번 title-judge) · script_check = 대본 자가 검사(17·1번)
    low_script = False
    for name in ("10-voice", "4-find", "6-story", "7-local"):
        f = folder / f"{name}.json"
        if not f.exists():
            continue
        spec = json.loads(f.read_text(encoding="utf-8"))
        if name == "10-voice" and viral_picks(day)[1] and not spec.get("inspired"):
            print(f"참고: 오늘 터진 쇼츠 후보가 있었는데 {f.name} 에 inspired 칸이 없어요. 터진 쇼츠에서 골랐으면 적고, "
                  "안 골랐으면 본 후보와 안 쓴 까닭을 마지막 보고에 한 줄 적어요 (rules/daily/shorts.md \"주제 고르기\").")
        if not spec.get("title_pick"):
            print(f"참고: {f.name} 에 title_pick 칸이 없어요. 제목 후보 2~3개를 python3 scripts/title_report.py 성적표로 견줘 "
                  "고르고 적어요 (rules/daily/shorts.md \"제목\").")
        if name == "10-voice":
            sc = spec.get("script_check") or {}
            if not sc:
                print(f"참고: {f.name} 에 script_check 칸이 없어요. 대본 자가 검사 여섯 가지로 10점 만점을 매겨 적어요 (rules/daily/voice.md \"대본\").")
            elif isinstance(sc.get("score"), (int, float)) and sc["score"] < 7:
                print(f"꼭 고쳐 주세요: {f.name} 대본 자가 검사가 {sc['score']}점이에요. 7점 아래면 고쳐 쓰거나 주제를 바꿔요 (rules/daily/voice.md \"대본\").")
                low_script = True
    try:  # 터진 쇼츠 응용 시험편을 만들었거나 안 만든 까닭을 적었는지 (2026-11-29). 막지는 않아요
        import viral_test
        msg = viral_test.check(day.isoformat())
        if msg:
            print(msg)
    except Exception as e:
        print(f"참고: 시험편 기록을 못 봤어요 ({e})")
    # 저녁 추천 메뉴를 후보 사전 점수(dinner_pick.py)로 골랐는지 (2026-11-12). 막지는 않아요
    f = folder / "3-dinner.json"
    if f.exists() and not (json.loads(f.read_text(encoding="utf-8")).get("menu_pick") or {}).get("menus"):
        print("참고: 3-dinner.json 에 menu_pick 칸이 없어요. python3 scripts/dinner_pick.py 후보 18개를 견줘 고른 네 메뉴와 까닭을 적고, "
              "python3 scripts/dinner_pick.py --save 로 추천 이력을 새로 써요 (rules/daily/dinner.md \"메뉴 고르기\").")
    unchecked = blog_photo_check(day)
    scrap_bad = False
    try:  # 사진 소재: 소재 기록과 보낼 설계도 검사 (2026-11-23, rules/scrap.md)
        import scraps
        probs = scraps.topic_problems() + [x for _, plan in scraps.plan_files(("review",)) for x in scraps.plan_problems(plan)]
        for x in probs:
            print("꼭 고쳐 주세요(사진 소재): " + x)
        scrap_bad = bool(probs)
        fresh, plans = scraps.work_waiting()
        if fresh or plans:
            print(f"꼭 해 주세요: 사진 소재가 남아 있어요(새 사진 {fresh}장, 버튼 누른 설계도 {len(plans)}개). rules/scrap.md 대로 끝내요.")
            scrap_bad = True
    except Exception as e:
        print(f"사진 소재 검사를 못 했어요: {type(e).__name__}: {e}")
    return 1 if found or missing or no_cards or unchecked or low_script or scrap_bad else 0


# 사진 검수 시트·shows·match 는 매일 실행이 직접 채울 수 있어요. 나머지 '확인 필요'(이력 겹침, 이용 조건 등)는 사람 몫이라 막지 않아요.
BLOG_PHOTO_AREAS = ("사진 확인", "사진 일치")


def blog_photo_check(day):
    """그날 블로그 초안의 사진 검수가 비었으면 알려 줘요. 비면 13시 네이버 발행이 검수에서 멈춰요.
    10-26·10-28 매일 실행이 초안을 맨 끝에 쓰고 검수를 건너뛰어 두 번 다 멈춰서 넣은 검사예요 (2026-10-28)."""
    import gate
    todo = 0
    for f in sorted((ROOT / "blog").glob(f"{day.isoformat()}-*.json")):
        result = gate.evaluate(f)
        if result["verdict"] == "통과":
            print(f"블로그 초안 검수: {f.name} 통과")
            continue
        photo = [m for area, lv, m in result["findings"] if area in BLOG_PHOTO_AREAS and lv != "참고"]
        if photo:
            todo += 1
            print(f"꼭 고쳐 주세요: 블로그 초안 {f.name} 의 사진 검수가 비었어요. 그대로 두면 13시 네이버 발행이 멈춰요. "
                  f"python3 scripts/review_sheet.py blog/{f.name} /tmp/시트.jpg 로 시트를 열어 보고, 사진마다 shows·match 와 "
                  "review.photo_sheet 를 적은 뒤 끝내요 (PROMPT.md 7-1).")
            for m in photo[:3]:
                print("  " + m[:160])
        else:
            print(f"블로그 초안 검수: {f.name} {result['verdict']} — 사람이 볼 것이라 13시에 보류돼요. 까닭을 마지막 보고에 적어요.")
            for line in gate.reasons(result, 3):
                print("  " + line)
    return todo


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("day", nargs="?", help="YYYY-MM-DD (없으면 오늘, 한국 시간)")
    ap.add_argument("--show", help="파일 하나를 보여 줘요 (blog, rules/weekday/blog.md 처럼)")
    ap.add_argument("--check", metavar="DAY", help="그날 설계도의 보류 칸·빠진 내레이션 쇼츠·블로그 사진 검수 검사")
    a = ap.parse_args()
    if a.check:
        sys.exit(check(date.fromisoformat(a.check)))
    if a.show:
        hits = [p for p in (ROOT / "rules").rglob("*.md") if "_hold" not in p.parts
                and (p.stem == a.show or p.relative_to(ROOT).as_posix() == a.show)]
        if not hits:
            sys.exit(f"그런 규칙 파일이 없어요: {a.show}")
        print(hits[0].read_text(encoding="utf-8"))
        return
    day = date.fromisoformat(a.day) if a.day else datetime.now(KST).date()
    now, later, maybe = pick(day)
    print(f"{day.isoformat()} {WEEK[day.weekday()]}요일. PROMPT.md(공통 규칙)에 더해 아래 파일을 Read 로 끝까지 읽어요.")
    print("지금 읽을 파일:")
    for path, why in now:
        print(f"  {path}  ({why}, {size(path):,}자)")
    print("그 차례에 읽을 파일 (그 일을 시작하기 직전에 꼭 읽는다):")
    for path, why in later:
        print(f"  {path}  ({why}, {size(path):,}자)")
    print("정했을 때 읽을 파일:")
    for path, why in maybe:
        print(f"  {path}  ({why})")
    print("rules/_hold/ 는 보류 중인 규칙이라 읽지 않아요.")
    viral_hint(day)


def viral_picks(day):
    """state/yt_viral.json 에서 오늘 아침에 볼 가장 최근 기록(오늘 날짜보다 앞)의 날짜와 picks·leaders 를 줘요."""
    try:
        days = (read_json(ROOT / "state" / "yt_viral.json", {}) or {}).get("days") or {}
    except Exception:
        return None, []
    keys = sorted(k for k in days if k <= day.isoformat())
    if not keys:
        return None, []
    rec = days[keys[-1]] or {}
    return keys[-1], list(rec.get("picks") or []) + [dict(p, leader=True) for p in rec.get("leaders") or []]


def viral_hint(day):
    """내레이션 쇼츠는 터진 쇼츠에서 먼저 골라요 (2026-11-11, rules/daily/shorts.md). 후보를 여기서 바로 보여 줘요."""
    when, picks = viral_picks(day)
    if not picks:
        return
    print(f"터진 쇼츠 후보 (state/yt_viral.json {when}. 먼저 시험편 20-viral 이 하나 고르고(python3 scripts/viral_test.py cands), "
          "내레이션 쇼츠는 남은 것에서 — rules/daily/viral-test.md, rules/daily/shorts.md 다섯 단계):")
    for p in picks[:8]:
        tag = "leaders" if p.get("leader") else f"평소의 {p.get('multiple')}배"
        print(f"  [{tag}] {str(p.get('title', ''))[:50]} — {p.get('query', '')} · id {p.get('id', '')}")


if __name__ == "__main__":
    main()
