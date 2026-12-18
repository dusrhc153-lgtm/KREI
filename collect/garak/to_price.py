"""공사(서울 가락시장) 법인별 경락 자료(data/garak/<품목>/<YYYY-MM>.json)를 앱이 읽는 가격 파일로 바꿉니다.

data/price/<품목>.json  rows: [날짜, 중량kg, 금액원, {품종: [kg, 금액]}]
data/price/meta.json
앱의 대시보드·차트·전년/평년 비교·아이폰 위젯·잠금화면 알림이 모두 이 파일을 씁니다.
"""
import datetime as dt
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "garak"
OUT = ROOT / "data" / "price"
KST = dt.timezone(dt.timedelta(hours=9))
FRUITS = [("apple", "사과", 10), ("pear", "배", 15), ("grape", "포도", 2), ("peach", "복숭아", 4.5), ("mandarin", "감귤", 5), ("sweetpers", "단감", 10)]
RULES = [(r"부사|후지", "후지"), (r"아오리|쓰가루", "쓰가루"), (r"미[안얀]마", "미얀마"), (r"샤인", "샤인머스캣"), (r"[캠켐]벨", "캠벨얼리"), (r"거봉", "거봉"),
         (r"신고", "신고"), (r"원황", "원황"), (r"조생", "조생"), (r"한라봉", "한라봉"), (r"레드향", "레드향"), (r"천혜향", "천혜향"), (r"황금향", "황금향"),
         (r"시나노골드", "시나노골드"), (r"홍로", "홍로"), (r"감홍", "감홍"), (r"부유", "부유"), (r"태추", "태추")]


def canon(name, fruit):
    x = re.sub(rf"\(?{fruit}\)?", "", str(name or "")).replace(" ", "")
    for pat, nm in RULES:
        if re.search(pat, x):
            return nm
    x = re.sub(r"\(.*?\)", "", x) or x.replace("(", "").replace(")", "")
    x = re.sub(r"기타$", "", x).strip()
    return x or "기타"


def grades():
    """config/sources.json 의 garak_official.grades (예: ["상"]) 로 시작하는 등급만 씁니다."""
    try:
        g = json.loads((ROOT / "config" / "sources.json").read_text("utf-8")).get("garak_official", {}).get("grades")
    except Exception:
        g = None
    return g or ["상"]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    G = grades()
    meta = {"fetched_at": dt.datetime.now(KST).isoformat(timespec="minutes"), "market": "서울 가락시장",
            "source": "서울시농수산식품공사 오픈데이터 법인별 경락가 (6개 청과법인)", "grades": None, "fruits": []}
    meta["grades"] = G
    total = 0
    for fid, name, box in FRUITS:
        days = {}
        for f in sorted((SRC / fid).glob("*.json")) if (SRC / fid).exists() else []:
            days.update(json.loads(f.read_text("utf-8")))
        rows = []
        for d in sorted(days):
            kg = amt = 0.0
            var = {}
            for r in days[d]:
                if not any(str(r[1]).startswith(g) for g in G):
                    continue
                k, a = float(r[8] or 0), float(r[7] or 0)
                if k <= 0:
                    continue
                kg += k
                amt += a
                v = var.setdefault(canon(r[0], name), [0.0, 0.0])
                v[0] += k
                v[1] += a
            if kg > 0:
                rows.append([d, round(kg, 1), round(amt), {k: [round(v[0], 1), round(v[1])] for k, v in sorted(var.items(), key=lambda x: -x[1][0])}])
        (OUT / f"{fid}.json").write_text(json.dumps({"id": fid, "name": name, "box_kg": box, "rows": rows}, ensure_ascii=False, separators=(",", ":")), "utf-8")
        meta["fruits"].append({"id": fid, "name": name, "box_kg": box, "days": len(rows), "first": rows[0][0] if rows else None, "last": rows[-1][0] if rows else None})
        total += len(rows)
        print(f"{fid}: {len(rows)}일")
    if total:
        (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), "utf-8")


if __name__ == "__main__":
    main()
