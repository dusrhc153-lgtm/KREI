"""과일 관련 최신 뉴스를 받아 data/news.json 에 저장합니다 (네이버 뉴스 검색 API).

인증: 네이버 개발자센터(developers.naver.com) → Application 등록 → 사용 API '검색'
      GitHub Secrets: NAVER_CLIENT_ID, NAVER_CLIENT_SECRET  (하루 25,000회, 여기서는 하루 10여 회)
품목마다 시세·출하와 관련된 검색어 몇 개로 최신순 기사를 받아, 제목이 겹치는 것은 하나만 남깁니다.
표준 라이브러리만 씁니다.
"""
from __future__ import annotations

import datetime as dt
import email.utils
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from status import config, record  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "news.json"
KST = dt.timezone(dt.timedelta(hours=9))
URL = "https://openapi.naver.com/v1/search/news.json"

# 품목별 검색어. 제목이나 요약에 must 단어 중 하나가 있어야 남깁니다 (동음이의어 '배' 걸러내기).
TOPICS = {
    "apple": {"q": ["사과 가격", "사과 출하", "사과 작황"], "must": ["사과"]},
    "pear": {"q": ["배 가격 과일", "신고배", "배 출하 과수"], "must": ["신고", "배값", "배 가격", "배 출하", "배 작황", "배 농가", "사과·배", "사과와 배", "과일 배"]},
    "grape": {"q": ["포도 가격", "샤인머스캣 가격"], "must": ["포도", "샤인머스캣", "캠벨"]},
    "peach": {"q": ["복숭아 가격", "복숭아 출하"], "must": ["복숭아"]},
    "mandarin": {"q": ["감귤 가격", "만감류 가격"], "must": ["감귤", "귤", "한라봉", "레드향", "천혜향", "만감"]},
    "sweetpers": {"q": ["단감 가격", "단감 출하"], "must": ["단감", "감 가격"]},
}
KEEP_DAYS = 30
PER_FRUIT = 12


def clean(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


def search(q: str, cid: str, sec: str) -> list[dict]:
    url = URL + "?" + urllib.parse.urlencode({"query": q, "display": 30, "sort": "date"})
    req = urllib.request.Request(url, headers={"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": sec, "User-Agent": "fruit-dashboard/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8")).get("items", [])


def source_of(link: str) -> str:
    host = urllib.parse.urlparse(link).hostname or ""
    return re.sub(r"^(www|m|news)\.", "", host)


def main():
    conf = config().get("news", {})
    if conf.get("enabled") is False:
        print("관리자 설정에서 뉴스 수집이 꺼져 있습니다.")
        record("news", True, "꺼짐(관리자 설정)", enabled=False)
        return
    for fid, kws in (conf.get("keywords") or {}).items():
        if fid in TOPICS and kws:
            TOPICS[fid]["q"] = [k for k in kws if k.strip()][:5]
    global KEEP_DAYS
    KEEP_DAYS = int(conf.get("keep_days", KEEP_DAYS))
    cid, sec = os.environ.get("NAVER_CLIENT_ID", "").strip(), os.environ.get("NAVER_CLIENT_SECRET", "").strip()
    if not cid or not sec:
        print("NAVER_CLIENT_ID / NAVER_CLIENT_SECRET 이 없어 뉴스는 건너뜁니다.")
        record("news", False, "인증키(NAVER_CLIENT_ID/SECRET)가 없습니다")
        return
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"items": {}}
    cutoff = dt.datetime.now(KST) - dt.timedelta(days=KEEP_DAYS)
    out, fails = {}, []
    for fid, t in TOPICS.items():
        seen, rows = set(), []
        for it in old.get("items", {}).get(fid, []):
            rows.append(it)
            seen.add(re.sub(r"\W", "", it["t"])[:30])
        for q in t["q"]:
            try:
                got = search(q, cid, sec)
            except Exception as e:  # 한 검색어가 실패해도 나머지는 계속
                print(f"{fid} '{q}' 실패: {e}")
                fails.append(f"{q}: {e}")
                continue
            for it in got:
                title, desc = clean(it.get("title")), clean(it.get("description"))
                if not any(m in title + " " + desc for m in t["must"]):
                    continue
                key = re.sub(r"\W", "", title)[:30]
                if key in seen:
                    continue
                seen.add(key)
                d = email.utils.parsedate_to_datetime(it["pubDate"]).astimezone(KST)
                link = it.get("originallink") or it.get("link")
                rows.append({"t": title, "d": desc[:160], "u": link, "n": it.get("link"), "s": source_of(link), "at": d.isoformat(timespec="minutes")})
        rows = [r for r in rows if dt.datetime.fromisoformat(r["at"]) >= cutoff]
        rows.sort(key=lambda r: r["at"], reverse=True)
        out[fid] = rows[:PER_FRUIT]
        print(f"{fid}: {len(out[fid])}건")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    n = sum(len(v) for v in out.values())
    record("news", not fails or n > 0, f"기사 {n}건" + (f", 실패 {len(fails)}: {fails[-1]}" if fails else ""), enabled=True, items=n)
    OUT.write_text(json.dumps({"fetched_at": dt.datetime.now(KST).isoformat(timespec="minutes"), "source": "네이버 뉴스 검색", "items": out}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
