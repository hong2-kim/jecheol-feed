# -*- coding: utf-8 -*-
"""터진 쇼츠를 '분석할 거리'로 묶어 둬요. (2026-11-29 사용자: 터진 쇼츠를 보고만 말고 우리 시험 쇼츠로 만들자)
Claude 를 쓰지 않아요. ytstats 작업이 yt_viral.py 다음에 돌려요. 다음 날 06시 매일 실행이 이 묶음을 보고
주제 하나를 골라 분석하고 시험 쇼츠(videos/날짜/20-viral.json)를 만들어요(rules/daily/viral-test.md).

  python scripts/viral_pack.py              state/yt_viral.json 의 가장 최근 날짜 후보를 묶어 state/viral_pack.json 에 적어요
  python scripts/viral_pack.py --dry        적지 않고 화면에만
  python scripts/viral_pack.py --no-video   영상은 받지 않고 숫자·글·썸네일만
  python scripts/viral_pack.py --video-only 이 컴퓨터에서: 이미 묶인 후보에 영상 부분(장면·받아쓰기)만 채워요. API 키가 필요 없어요
                                            (윈도우 예약 작업 "먹고갈지도 터진 쇼츠 분석"이 15시·21시에 돌려요, scripts/viral-pack-local.cmd)

후보마다 모으는 것 (공개된 것만, 로그인하지 않아요)
- 설명·태그·좋아요·댓글 수, 좋아요 많은 댓글 몇 개(사람들이 무엇에 반응했는지)
- 썸네일 주소: 세로 썸네일(oardefault), 영상 25·50·75% 자리 장면(hq1~3). 매일 실행이 viral_test.py look 으로 받아 봐요.
- 영상 앞부분: yt-dlp 로 낮은 화질을 받을 수 있으면 0·1·2·3초와 그 뒤 장면 8개를 한 장으로 붙이고(릴리스 viral-pack 에 올림),
  소리를 받아써서(faster-whisper) 첫마디와 전개를 글로 남겨요. 장면 그림은 비공개 보관함 jecheol-photos/viral/날짜/ 에 둬요.
  깃허브 작업은 유튜브가 막아서(2026-11-29 "Failed to extract any player response") 'video' 칸에 까닭만 적고, 이 컴퓨터가 채워요.
- 기계 점수(auto): 평소 대비 배수 25 · 조회 규모 10 · 최신성 10 = 45점. 나머지 55점(대중성·궁금증·우리 방향)은 매일 실행이 매겨요.
남의 영상 파일은 분석에만 쓰고 저장소·영상에 넣지 않아요(받은 파일은 build/ 에 두었다가 지워요).
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from common import ROOT, log_error, read_json, write_json

sys.path.insert(0, str(Path(__file__).resolve().parent))
import yt_viral  # noqa: E402  (같은 키·같은 get)

PACK = ROOT / "state" / "viral_pack.json"
WORK = ROOT / "build" / "viral"
# 영상까지 받아 볼 후보 수와, 받지 않을 꼴(먹방·동물·연예인 개인 이야기는 음식 사실로 바꾸기 어려워요: rules/daily/shorts.md "가져오지 않는 것")
VIDEO_MAX = 5
NO_VIDEO = r"먹방|mukbang|asmr|강아지|고양이|댕댕|냥|브이로그|vlog|몰카|상황극"


def auto_score(r):
    """기계로 매길 수 있는 45점. 배수 16배에 25점(로그), 조회 100만에 10점, 0시간 10점→72시간 0점."""
    rise = 25 * min(max(math.log2(max(r["multiple"], 1)) / 4, 0), 1)
    size = 10 * min(max(math.log10(max(r["views"], 1) / 1e4) / 2, 0), 1)
    fresh = 10 * max(0.0, 1 - r["hours"] / 72)
    return {"rise": round(rise, 1), "size": round(size, 1), "fresh": round(fresh, 1), "sum": round(rise + size + fresh, 1)}


def details(ids):
    out = {}
    for v in yt_viral.get("videos", part="snippet,statistics", id=",".join(ids))["items"]:
        sn, st = v["snippet"], v["statistics"]
        out[v["id"]] = {"desc": re.sub(r"\s+", " ", sn.get("description", ""))[:600], "tags": (sn.get("tags") or [])[:15],
                        "likes": int(st.get("likeCount", 0)) if "likeCount" in st else None,
                        "comments": int(st.get("commentCount", 0)) if "commentCount" in st else None}
    return out


def top_comments(vid, n=6):
    try:
        res = yt_viral.get("commentThreads", part="snippet", videoId=vid, order="relevance", maxResults=20, textFormat="plainText")
    except Exception as e:  # 댓글을 막아 둔 영상
        return {"off": str(e)[:80]}
    rows = [{"t": re.sub(r"\s+", " ", c["snippet"]["topLevelComment"]["snippet"]["textOriginal"])[:140],
             "like": c["snippet"]["topLevelComment"]["snippet"].get("likeCount", 0)} for c in res.get("items", [])]
    return sorted(rows, key=lambda x: -x["like"])[:n]


def ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def grab(vid, sec):
    """낮은 화질로 받아 장면 한 장과 받아쓰기를 만들어요. (성공하면 {sheet, said, opening}, 아니면 {error})"""
    ff = ffmpeg()
    if not ff:
        return {"error": "ffmpeg 없음"}
    WORK.mkdir(parents=True, exist_ok=True)
    mp4 = WORK / f"{vid}.mp4"
    cmd = [sys.executable, "-m", "yt_dlp", "-q", "--no-warnings", "-f", "bv*[height<=640][ext=mp4]+ba[ext=m4a]/bv*[height<=640]+ba/18/worst", "--merge-output-format", "mp4",
           "--ffmpeg-location", ff, "-o", str(mp4), f"https://www.youtube.com/shorts/{vid}"]
    if shutil.which("node"):
        cmd[3:3] = ["--js-runtimes", "node"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    except Exception as e:
        return {"error": f"yt-dlp: {e}"[:200]}
    if not mp4.exists():
        err = (p.stderr or p.stdout or "").strip().splitlines()
        return {"error": ("yt-dlp: " + (err[-1] if err else "파일 없음"))[:200]}
    out = {}
    try:
        from PIL import Image, ImageDraw
        times = [0, 1, 2, 3] + [round(4 + (max(sec, 6) - 4.5) * i / 7, 1) for i in range(8)]
        tiles = []
        for t in times:
            jpg = WORK / f"{vid}-{t}.jpg"
            subprocess.run([ff, "-y", "-loglevel", "error", "-ss", str(t), "-i", str(mp4), "-frames:v", "1", "-vf", "scale=240:-2", str(jpg)],
                           capture_output=True, timeout=60)  # 끝을 넘은 자리는 그림 없이 넘어가요
            if jpg.exists():
                tiles.append((t, Image.open(jpg).convert("RGB")))
        if tiles:
            w, h = 240, 427
            sheet = Image.new("RGB", (w * 4, (h + 26) * 3), "white")
            d = ImageDraw.Draw(sheet)
            for i, (t, im) in enumerate(tiles):
                im = im.resize((w, int(im.height * w / im.width)))
                x, y = (i % 4) * w, (i // 4) * (h + 26)
                sheet.paste(im.crop((0, 0, w, min(h, im.height))), (x, y + 26))
                d.text((x + 6, y + 6), f"{t}s" + ("  (opening)" if i < 4 else ""), fill="black")
            path = WORK / f"{vid}-sheet.jpg"
            sheet.save(path, quality=72)
            out["sheet_file"] = str(path)
    except Exception as e:
        out["sheet_error"] = str(e)[:150]
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel(os.environ.get("VIRAL_WHISPER", "base"), device="cpu", compute_type="int8")
        segs, _ = model.transcribe(str(mp4), language="ko", vad_filter=True)
        said = [{"s": round(s.start, 1), "t": s.text.strip()} for s in segs if s.text.strip()]
        out["said"] = said[:40]
        out["opening"] = " ".join(x["t"] for x in said if x["s"] < 3.5)[:200]
    except Exception as e:
        out["said_error"] = str(e)[:150]
    return out


def upload(day, files):
    """장면 그림을 비공개 보관함 jecheol-photos 의 viral/날짜/ 에 올려요. 남의 영상 화면이라 공개 저장소·릴리스에는 두지 않아요.
    열쇠는 PHOTOS_TOKEN(깃허브 작업) 또는 이 컴퓨터의 git 자격 증명(scripts/vault_put.py 와 같음)."""
    if not files:
        return True
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "vault_put.py"), f"viral/{day}", *files, "--replace"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    if p.returncode:
        log_error("viral_pack:upload", (p.stdout + p.stderr)[-300:])
    return p.returncode == 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    dry, no_video, video_only = "--dry" in sys.argv, "--no-video" in sys.argv, "--video-only" in sys.argv
    days = (read_json(ROOT / "state" / "yt_viral.json", {}) or {}).get("days") or {}
    if not days:
        print("state/yt_viral.json 이 비어 있어요.")
        return
    day = sorted(days)[-1]
    rows = (days[day].get("picks") or []) + (days[day].get("leaders") or [])
    pack = read_json(PACK, {}) or {}
    have = pack.get(day) or {}
    if video_only:  # 이 컴퓨터: 깃허브 작업이 묶어 둔 것에 영상 부분만 채워요(유튜브가 깃허브 작업의 영상 받기를 막아요, 11-29 확인)
        rows = [r for r in rows if r["id"] in have]
        info = {r["id"]: {k: have[r["id"]].get(k) for k in ("desc", "tags", "likes", "comments")} for r in rows}
    else:
        info = details([r["id"] for r in rows]) if rows else {}
    items, uploads = {}, []
    order = sorted(rows, key=lambda r: -auto_score(r)["sum"])
    tries = 0
    for r in order:
        old = have.get(r["id"]) or {}
        it = {k: r.get(k) for k in ("title", "channel", "subs", "views", "median", "multiple", "hours", "formulas", "query", "url")}
        it.update(info.get(r["id"], {}))
        it["auto"] = auto_score(r)
        it["thumbs"] = {"vertical": f"https://i.ytimg.com/vi/{r['id']}/oardefault.jpg",
                        "frames": [f"https://i.ytimg.com/vi/{r['id']}/hq{i}.jpg" for i in (1, 2, 3)]}
        it["top_comments"] = old.get("top_comments") if (old.get("top_comments") or video_only) else top_comments(r["id"])
        skip = re.search(NO_VIDEO, (r["title"] + " " + r["channel"]).lower())
        if old.get("video", {}).get("sheet") or old.get("video", {}).get("said"):
            it["video"] = old["video"]
        elif no_video or dry:
            it["video"] = {"skipped": "--no-video" if no_video else "--dry"}
        elif skip:
            it["video"] = {"skipped": "먹방·동물·브이로그 꼴이라 받지 않았어요"}
        elif tries >= VIDEO_MAX:
            it["video"] = {"skipped": f"점수 위 {VIDEO_MAX}개만 받아요"}
        else:
            tries += 1
            sec = 60
            try:
                sec = yt_viral.videos([r["id"]])[r["id"]]["sec"]
            except Exception:
                pass
            got = grab(r["id"], sec)
            if got.get("sheet_file"):
                dst = WORK / f"{r['id']}.jpg"
                shutil.copy(got.pop("sheet_file"), dst)
                uploads.append(str(dst))
                got["sheet"] = f"viral/{day}/{r['id']}.jpg"  # 보관함 안 경로. 매일 실행에서는 ../jecheol-photos/ 아래
            got["sec"] = sec
            it["video"] = got
        items[r["id"]] = it
        v = it["video"]
        print(f"{it['auto']['sum']:>4}점 {r['multiple']:>5}배 {r['title'][:36]} | 댓글 {len(it['top_comments']) if isinstance(it['top_comments'], list) else '막힘'}"
              f" | 영상 {'장면·받아쓰기' if v.get('sheet') or v.get('said') else (v.get('skipped') or v.get('error') or '?')}")
    if dry:
        return
    if uploads and not upload(day, uploads):
        for vid, it in items.items():  # 못 올렸으면 보관함 경로를 지우고 이 컴퓨터에만 남겨요(build/ 는 저장소에 올라가지 않음)
            if it["video"].get("sheet") and (WORK / f"{vid}.jpg").exists():
                it["video"].pop("sheet")
                keep = ROOT / "build" / "viral-sheets"
                keep.mkdir(parents=True, exist_ok=True)
                shutil.copy(WORK / f"{vid}.jpg", keep / f"{day}-{vid}.jpg")
                it["video"]["sheet_local"] = f"build/viral-sheets/{day}-{vid}.jpg"
                it["video"]["sheet_error"] = "보관함에 못 올렸어요"
    pack[day] = items
    write_json(PACK, dict(sorted(pack.items())[-10:]))
    shutil.rmtree(WORK, ignore_errors=True)
    print(f"state/viral_pack.json {day}: {len(items)}개")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log_error("viral_pack", e)
        raise
