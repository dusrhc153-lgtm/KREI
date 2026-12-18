"""과일 관련 최신 뉴스를 받아 data/news.json 에 저장합니다.

기본: 구글 뉴스 RSS(한국어) — 키가 필요 없습니다.
선택: GitHub Secrets에 NAVER_CLIENT_ID, NAVER_CLIENT_SECRET 이 있으면 네이버 뉴스 검색 API도 함께 씁니다.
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
import xml.etree.ElementTree as ET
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
    "pear": {"q": ["배 가격 과일", "신고배", "배 출하 과수"], "must": ["신고배", "나주배", "배값", "배 가격", "배 출하", "배 작황", "배 농가", "배 재배", "배 수출", "배 과원", "사과·배", "사과와 배", "과일 배", "·배·", "배·"]},
    "grape": {"q": ["포도 가격", "샤인머스캣 가격"], "must": ["포도", "샤인머스캣", "캠벨"]},
    "peach": {"q": ["복숭아 가격", "복숭아 출하"], "must": ["복숭아"]},
    "mandarin": {"q": ["감귤 가격", "만감류 가격"], "must": ["감귤", "귤", "한라봉", "레드향", "천혜향", "만감"]},
    "sweetpers": {"q": ["단감 가격", "단감 출하"], "must": ["단감", "감 가격"]},
}
KEEP_DAYS = 30
# 쇼핑몰 상품, 번역 기사, 블로그는 뺍니다.
BLOCK_SRC = re.compile(r"toss\.im|vietnam\.vn|blog|cafe|coupang|11st|gmarket|auction|ssg\.com|kurly", re.I)
BLOCK_TITLE = re.compile(r"\d+\s*(kg|g|ml)\s*,|\d+\s*박스|\d+\s*개입|블로그", re.I)


def ok(row: dict, must: list[str]) -> bool:
    text = row["t"] + " " + row.get("d", "")
    return (any(m in text for m in must) and not BLOCK_SRC.search(row.get("s", "") + " " + (row.get("u") or ""))
            and not BLOCK_TITLE.search(row["t"]))
PER_FRUIT = 12


def clean(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


def search(q: str, cid: str, sec: str) -> list[dict]:
    url = URL + "?" + urllib.parse.urlencode({"query": q, "display": 30, "sort": "date"})
    req = urllib.request.Request(url, headers={"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": sec, "User-Agent": "fruit-dashboard/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8")).get("items", [])


GNEWS = "https://news.google.com/rss/search"


def google(q: str) -> list[dict]:
    """구글 뉴스 RSS를 네이버 결과와 같은 모양으로 바꿔 돌려줍니다."""
    url = GNEWS + "?" + urllib.parse.urlencode({"q": q + " when:14d", "hl": "ko", "gl": "KR", "ceid": "KR:ko"})
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (fruit-dashboard)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return parse_rss(r.read())


def parse_rss(raw: bytes) -> list[dict]:
    out = []
    for it in ET.fromstring(raw).iter("item"):
        src = it.find("source")
        name = (src.text or "").strip() if src is not None else ""
        title = it.findtext("title") or ""
        if name and title.endswith(" - " + name):
            title = title[: -len(name) - 3]
        out.append({"title": title, "description": "", "pubDate": it.findtext("pubDate"),
                    "originallink": it.findtext("link"), "link": it.findtext("link"), "press": name})
    return out


def google_real_url(link: str) -> str | None:
    """구글 뉴스 중계 주소(news.google.com/rss/articles/…)를 원래 기사 주소로 바꿉니다. 실패하면 None."""
    m = re.search(r"/articles/([^?/]+)", link or "")
    if not m or "news.google.com" not in link:
        return None
    aid = m.group(1)
    try:
        req = urllib.request.Request(f"https://news.google.com/articles/{aid}?hl=ko&gl=KR&ceid=KR:ko", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            page = r.read().decode("utf-8", "replace")
        sg = re.search(r'data-n-a-sg="([^"]+)"', page)
        ts = re.search(r'data-n-a-ts="([^"]+)"', page)
        if not sg or not ts:
            return None
        inner = json.dumps(["garturlreq", [["X", "X", ["X", "X"], None, None, 1, 1, "KR:ko", None, 1, None, None, None, None, None, 0, 1],
                                           "X", "X", 1, [1, 1, 1], 1, 1, None, 0, 0, None, 0], aid, int(ts.group(1)), sg.group(1)])
        body = urllib.parse.urlencode({"f.req": json.dumps([[["Fbv4je", inner]]])}).encode()
        req = urllib.request.Request("https://news.google.com/_/DotsSplashUi/data/batchexecute", data=body,
                                     headers={"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8", "User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            txt = r.read().decode("utf-8", "replace")
        data = json.loads(txt.split("\n\n", 1)[1])
        url = json.loads(data[0][2])[1]
        return url if url.startswith("http") else None
    except Exception as e:  # 바꾸지 못하면 앱이 제목 검색 링크로 대신 엽니다
        print("구글 주소 변환 실패:", e)
        return None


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
    engines = [("구글 뉴스", google)]
    if cid and sec:
        engines.append(("네이버", lambda q: search(q, cid, sec)))
    else:
        print("네이버 키가 없어 구글 뉴스 RSS만 씁니다.")
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"items": {}}
    cutoff = dt.datetime.now(KST) - dt.timedelta(days=KEEP_DAYS)
    out, fails, fixes = {}, [], [0]
    for fid, t in TOPICS.items():
        seen, rows = set(), []
        for it in old.get("items", {}).get(fid, []):
            if not ok(it, t["must"]):
                continue
            if "news.google.com" in (it.get("u") or "") and fixes[0] < 80:
                fixes[0] += 1
                it["u"] = google_real_url(it["u"]) or it["u"]
            rows.append(it)
            seen.add(re.sub(r"\W", "", it["t"])[:30])
        for q, (ename, fn) in [(q, e) for q in t["q"] for e in engines]:
            try:
                got = fn(q)
            except Exception as e:  # 한 검색어가 실패해도 나머지는 계속
                print(f"{fid} '{q}' {ename} 실패: {e}")
                fails.append(f"{ename} {q}: {e}")
                continue
            for it in got:
                title, desc = clean(it.get("title")), clean(it.get("description"))
                key = re.sub(r"\W", "", title)[:30]
                if key in seen:
                    continue
                seen.add(key)
                d = email.utils.parsedate_to_datetime(it["pubDate"]).astimezone(KST)
                link = it.get("originallink") or it.get("link")
                row = {"t": title, "d": desc[:160], "u": link, "n": it.get("link"), "s": it.get("press") or source_of(link), "at": d.isoformat(timespec="minutes")}
                if ok(row, t["must"]):
                    if "news.google.com" in (row["u"] or ""):
                        row["u"] = google_real_url(row["u"]) or row["u"]
                    rows.append(row)
        rows = [r for r in rows if dt.datetime.fromisoformat(r["at"]) >= cutoff]
        rows.sort(key=lambda r: r["at"], reverse=True)
        out[fid] = rows[:PER_FRUIT]
        print(f"{fid}: {len(out[fid])}건")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    n = sum(len(v) for v in out.values())
    record("news", not fails or n > 0, f"기사 {n}건" + (f", 실패 {len(fails)}: {fails[-1]}" if fails else ""), enabled=True, items=n)
    OUT.write_text(json.dumps({"fetched_at": dt.datetime.now(KST).isoformat(timespec="minutes"), "source": " + ".join(e[0] for e in engines), "items": out}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
