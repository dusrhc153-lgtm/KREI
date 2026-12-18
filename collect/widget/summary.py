"""아이폰 위젯(Scriptable)이 읽는 작은 요약 파일 data/widget.json 을 만듭니다.

앱 화면과 같은 방식으로 계산합니다.
- 이번 주: 월요일부터 마지막 거래일까지, 가격 = 총금액 / 총물량(kg)
- 전년: 364일 전 같은 구간
- 평년: 1~5년 전 같은 구간 중 최고·최저를 뺀 3개 평균(5년이 안 되면 단순 평균)
"""
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "price"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "data" / "widget.json"
ALIAS = {"후지": "부사(후지)", "쓰가루": "아오리(쓰가루)"}
D = dt.date.fromisoformat


def series(rows, variety):
    out = {}
    for r in rows:
        if variety:
            v = (r[3] or {}).get(variety) if len(r) > 3 else None
            if v and v[0] > 0:
                out[D(r[0])] = (v[0], v[1])
        elif r[1] > 0:
            out[D(r[0])] = (r[1], r[2])
    return out


def price(s, a, b):
    kg = amt = 0.0
    d = a
    while d <= b:
        if d in s:
            kg += s[d][0]
            amt += s[d][1]
        d += dt.timedelta(days=1)
    return (amt / kg if kg else None), kg


def normal(xs):
    xs = sorted(x for x in xs if x)
    if not xs:
        return None
    if len(xs) >= 5:
        xs = xs[1:-1]
    return sum(xs) / len(xs)


def pct(a, b):
    return round((a / b - 1) * 100, 1) if a and b else None


def summarize(s):
    if not s:
        return None
    last = max(s)
    start = last - dt.timedelta(days=last.weekday())
    p, kg = price(s, start, last)
    prev = [price(s, start - dt.timedelta(days=364 * k), last - dt.timedelta(days=364 * k))[0] for k in range(1, 6)]
    weeks = []  # 최근 12주 가격(작은 추이선)
    for k in range(11, -1, -1):
        a = start - dt.timedelta(days=7 * k)
        weeks.append(round(price(s, a, min(a + dt.timedelta(days=6), last))[0] or 0))
    return {"p": round(p), "py": pct(p, prev[0]), "pn": pct(p, normal(prev)), "t": round(kg / 1000, 1),
            "from": start.isoformat(), "to": last.isoformat(), "w": weeks}


def main():
    meta = json.loads((SRC / "meta.json").read_text("utf-8")) if (SRC / "meta.json").exists() else {}
    items, last = [], None
    for f in meta.get("fruits", []):
        p = SRC / f"{f['id']}.json"
        if not p.exists():
            continue
        rows = json.loads(p.read_text("utf-8")).get("rows", [])
        if not rows:
            continue
        tot = {}
        for r in rows[-400:]:
            for k, v in ((r[3] if len(r) > 3 else None) or {}).items():
                tot[k] = tot.get(k, 0) + v[0]
        for v in [""] + sorted(tot, key=tot.get, reverse=True)[:8]:
            sm = summarize(series(rows, v))
            if not sm:
                continue
            name = f["name"] + (" " + ALIAS.get(v, v) if v else "")
            items.append({"id": f["id"], "v": v, "name": name, "short": ALIAS.get(v, v) if v else f["name"], "box": f.get("box_kg"), **sm})
            last = max(last or sm["to"], sm["to"])
    if not items:
        print("가격 자료가 없어 위젯 요약을 만들지 않습니다.")
        return
    OUT.write_text(json.dumps({"updated": last, "made": dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec="minutes"),
                               "market": "가락시장", "items": items}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"위젯 요약 {len(items)}개 → {OUT}")


if __name__ == "__main__":
    main()
