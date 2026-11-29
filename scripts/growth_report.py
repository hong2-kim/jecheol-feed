# -*- coding: utf-8 -*-
"""채널 성장 성적표 (2026-11-29 사용자: 조회수·구독자 증가가 최우선, 실제 성과로 제작 방식을 고쳐 나가기).
Claude 를 쓰지 않고 state/yt_stats.json 만 읽어요. 매일 실행이 주제·꼴을 정하기 전에 보고, PROMPT.md "채널 성장 우선" 절대로 씁니다.

  python3 scripts/growth_report.py [--days 30]

보여 주는 것: 구독자 흐름, 종류별 조회수 중앙값, 잘 된 것·안 된 것, 제목 길이별 성과, 조회수가 멈추는 날,
좋아요·댓글 비율. 시청 지속 시간·구독 전환은 공개 API 로 못 읽어요(유튜브 스튜디오 분석 권한이 있어야 해요).
"""
import statistics as st
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, read_json  # noqa: E402

KINDS = {"저녁": "저녁 TOP 5", "저녁추천": "저녁 추천", "발견": "발견형", "소식": "뉴스 카드", "유행": "트렌드", "제철": "제철",
         "지역": "지역", "이야기": "이야기", "세계": "세계 축제", "해외": "해외 트렌드", "해설": "내레이션"}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    span = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 30
    d = read_json(ROOT / "state" / "yt_stats.json", {}) or {}
    days, kinds = d.get("days") or {}, d.get("kinds") or {}
    if not days:
        print("state/yt_stats.json 이 비어 있어요.")
        return
    snaps = sorted(days)
    today = date.fromisoformat(snaps[-1])
    since = today - timedelta(days=span)
    last = days[snaps[-1]]["videos"]
    subs = [(s, days[s].get("subs")) for s in snaps if date.fromisoformat(s) >= since]
    print(f"📈 채널 성장 성적표 ({snaps[-1]} 기준, 최근 {span}일)")
    if subs:
        print(f"구독자 {subs[0][1]} → {subs[-1][1]}명 ({subs[-1][1] - subs[0][1]:+d}) · 전체 쇼츠 {len(last)}편 · 전체 조회수 {sum(v['v'] for v in last.values()):,}")
    rows = []
    for vid, v in last.items():
        up = date.fromisoformat(v["at"][:10])
        if up < since or (today - up).days < 3:  # 사흘은 지나야 비교가 돼요(첫날 300회쯤에서 대부분 멈춰요)
            continue
        rows.append({"v": v["v"], "l": v["l"], "c": v["c"], "t": v["t"], "k": KINDS.get(kinds.get(vid), kinds.get(vid) or "?"), "up": up})
    if not rows:
        print("비교할 만큼 지난 쇼츠가 없어요.")
        return
    med = st.median(r["v"] for r in rows)
    print(f"사흘 넘은 쇼츠 {len(rows)}편 · 중앙값 {med:,.0f}회 · 1,000회 넘은 것 {sum(r['v'] >= 1000 for r in rows)}편")
    views = sum(r["v"] for r in rows)
    print(f"좋아요 {sum(r['l'] for r in rows) / views * 100:.2f}% · 댓글 {sum(r['c'] for r in rows) / views * 100:.3f}% (조회수 대비)")
    print("\n종류별 (편수 · 중앙값 · 최고)")
    g = defaultdict(list)
    for r in rows:
        g[r["k"]].append(r["v"])
    for k, vs in sorted(g.items(), key=lambda x: -st.median(x[1])):
        mark = " ▲" if st.median(vs) > med * 1.2 else " ▼" if st.median(vs) < med * 0.8 else ""
        print(f"  {k}: {len(vs)}편 · {st.median(vs):,.0f} · {max(vs):,}{mark}")
    print("\n잘 된 것 TOP 8 (주제·첫 물음·제목 꼴을 다음 기획에 다시 쓴다)")
    for r in sorted(rows, key=lambda r: -r["v"])[:8]:
        print(f"  {r['v']:,} [{r['k']}] {r['t'][:56]} (좋아요 {r['l']}·댓글 {r['c']})")
    print("안 된 것 5 (같은 꼴을 줄인다)")
    for r in sorted(rows, key=lambda r: r["v"])[:5]:
        print(f"  {r['v']:,} [{r['k']}] {r['t'][:56]}")
    print("\n제목 길이별 중앙값")
    for lo, hi in ((0, 30), (30, 45), (45, 200)):
        vs = [r["v"] for r in rows if lo <= len(r["t"]) < hi]
        if vs:
            print(f"  {lo}~{hi - 1}자: {len(vs)}편 · {st.median(vs):,.0f}")
    curve = defaultdict(list)
    for s in snaps:
        for vid, v in days[s]["videos"].items():
            age = (date.fromisoformat(s) - date.fromisoformat(v["at"][:10])).days
            if age in (1, 3, 7) and date.fromisoformat(v["at"][:10]) >= since:
                curve[age].append(v["v"])
    if curve:
        print("\n올린 뒤 조회수 중앙값: " + " · ".join(f"{a}일 {st.median(curve[a]):,.0f}" for a in sorted(curve)))
        print("  (1일과 7일이 거의 같으면 피드 첫 시험 노출에서 멈춘 것 → 첫 3초·썸네일·끝까지 보기가 약하다는 뜻)")


if __name__ == "__main__":
    main()
