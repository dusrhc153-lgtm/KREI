"""가락시장 과일 시세(가격·거래량)를 받아 data/price/ 에 저장합니다.

자료: 한국농수산식품유통공사_전국 공영도매시장 정산정보 (공공데이터포털 15141809)
     https://apis.data.go.kr/B552845/katSale/trades , 서울가락(110001)
한 행 = 법인·품목·등급·산지별 정산 묶음. unit_tot_qty = 총 kg, totprc = 총 금액(원).
그날 품목 가격(원/kg) = 총 금액 합 / 총 kg 합 (거래량 가중 평균).

인증키: 환경변수 DATA_GO_KR_KEY (GitHub → Settings → Secrets and variables → Actions)

사용법:
  python collect/price/fetch.py                       # 최근 14일 다시 받기 (매일 자동 실행)
  python collect/price/fetch.py --backfill 2020-01-01 # 지난 자료 채우기 (끊겨도 이어서 받음)
  python collect/price/fetch.py --days 30             # 최근 30일 다시 받기
표준 라이브러리만 씁니다.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from status import config, record  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "price"
CFG = json.loads((Path(__file__).with_name("fruits.json")).read_text(encoding="utf-8"))
KST = dt.timezone(dt.timedelta(hours=9))
calls = 0


def log(*a):
    print(*a, flush=True)


def today_kst() -> dt.date:
    return dt.datetime.now(KST).date()


def rjson(p: Path, default):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def wjson(p: Path, obj, compact=True):
    p.parent.mkdir(parents=True, exist_ok=True)
    txt = json.dumps(obj, ensure_ascii=False, separators=(",", ":") if compact else None, indent=None if compact else 1)
    p.write_text(txt + "\n", encoding="utf-8")


def num(s) -> float:
    try:
        return float(str(s).replace(",", "").strip())
    except (TypeError, ValueError):
        return 0.0


def get(params: dict, key: str, tries: int = 4) -> dict:
    global calls
    q = urllib.parse.urlencode(params, safe="[]:")
    k = key if "%" in key else urllib.parse.quote(key, safe="")  # 인코딩·디코딩 키 둘 다 받음
    url = f"{CFG['url']}?serviceKey={k}&{q}"
    last = None
    for i in range(tries):
        calls += 1
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "fruit-dashboard/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read().decode("utf-8", errors="replace")
            if raw.lstrip().startswith("<"):
                raise RuntimeError("XML 응답(인증키 오류일 수 있음): " + raw[:300])
            obj = json.loads(raw)
            head = (obj.get("response") or {}).get("header") or {}
            code = str(head.get("resultCode", "0"))
            if code not in ("0", "00"):
                raise RuntimeError(f"응답 오류 {head}")
            return obj
        except Exception as e:  # 일시 장애면 잠시 쉬고 다시
            last = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"요청 실패 ({last})")


def items_of(obj) -> tuple[list[dict], int]:
    body = (obj.get("response") or {}).get("body") or {}
    total = int(num(body.get("totalCount")))
    it = body.get("items")
    if isinstance(it, dict):
        it = it.get("item", [])
    if isinstance(it, dict):
        it = [it]
    return (it or []), total


def day_rows(d: dt.date, key: str, lclsf: str | None) -> list[dict]:
    rows, page = [], 1
    while True:
        p = {"pageNo": page, "numOfRows": CFG["rows_per_page"], "returnType": "json",
             "cond[trd_clcln_ymd::EQ]": d.isoformat(), "cond[whsl_mrkt_cd::EQ]": CFG["market_code"]}
        if lclsf:
            p["cond[gds_lclsf_cd::EQ]"] = lclsf
        got, total = items_of(get(p, key))
        rows += got
        if not got or len(rows) >= total:
            return rows
        page += 1


def which_fruit(r: dict) -> str | None:
    m = str(r.get("gds_mclsf_nm", "")).strip()
    s = str(r.get("gds_sclsf_nm", "")).strip()
    if any(w in m or w in s for w in CFG["exclude_words"]):
        return None
    for f in CFG["fruits"]:
        for rule in f["match"]:
            if m != rule["m"]:
                continue
            if "s_has" in rule and not any(x in s for x in rule["s_has"]):
                continue
            return f["id"]
    return None


def kg_of(r: dict) -> float:
    u = str(r.get("unit_nm", "")).strip().lower()
    q = num(r.get("unit_tot_qty"))
    return q if u == "kg" else q / 1000 if u == "g" else 0.0


def aggregate(rows: list[dict], names: dict) -> dict[str, list]:
    """{과일id: [총kg, 총금액, {품종: [kg, 금액]}]}"""
    out: dict[str, list] = {}
    for r in rows:
        lc, mn, sn = (str(r.get(k, "")).strip() for k in ("gds_lclsf_nm", "gds_mclsf_nm", "gds_sclsf_nm"))
        fid = which_fruit(r)
        if lc.startswith("과") or fid:  # 과실류 이름 목록 기록 (설정 점검용)
            names.setdefault(f"{lc} / {mn}", {})[sn] = names.get(f"{lc} / {mn}", {}).get(sn, 0) + 1
        if not fid:
            continue
        kg, amt = kg_of(r), num(r.get("totprc"))
        if kg <= 0 or amt <= 0:
            continue
        a = out.setdefault(fid, [0.0, 0.0, {}])
        a[0] += kg
        a[1] += amt
        v = a[2].setdefault(sn or "기타", [0.0, 0.0])
        v[0] += kg
        v[1] += amt
    for a in out.values():
        a[0], a[1] = round(a[0], 1), round(a[1])
        a[2] = {k: [round(x[0], 1), round(x[1])] for k, x in sorted(a[2].items(), key=lambda kv: -kv[1][0])}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backfill", help="이 날짜(YYYY-MM-DD)부터 아직 안 받은 날을 채움")
    ap.add_argument("--days", type=int, default=14, help="최근 며칠을 다시 받을지")
    ap.add_argument("--max-minutes", type=float, default=300)
    ap.add_argument("--max-calls", type=int, default=9000, help="개발계정 하루 10,000회 한도 안에서")
    a = ap.parse_args()

    conf = config().get("price", {})
    if conf.get("enabled") is False:
        log("관리자 설정에서 가격 수집이 꺼져 있습니다.")
        record("price", True, "꺼짐(관리자 설정)", enabled=False)
        return
    if not a.backfill and conf.get("recent_days"):
        a.days = int(conf["recent_days"])
    key = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if not key:
        record("price", False, "인증키(DATA_GO_KR_KEY)가 없습니다")
        log("DATA_GO_KR_KEY 가 없어 가격 수집을 건너뜁니다. 관리자 메뉴에서 넣어 주세요.")
        return

    state = rjson(OUT / "_state.json", {"done": {}, "lclsf": []})
    names = rjson(OUT / "_names.json", {})
    series = {f["id"]: {r[0]: r for r in rjson(OUT / f"{f['id']}.json", {}).get("rows", [])} for f in CFG["fruits"]}

    end = today_kst()
    recent = [end - dt.timedelta(days=i) for i in range(a.days)]
    todo = sorted(recent)
    if a.backfill:
        d = dt.date.fromisoformat(a.backfill)
        cutoff = end - dt.timedelta(days=a.days)
        old = []
        while d < cutoff:
            if d.isoformat() not in state["done"]:
                old.append(d)
            d += dt.timedelta(days=1)
        todo = sorted(old, reverse=True) + todo  # 최근 쪽부터 채움
    t0 = time.monotonic()
    n_new = 0
    errors: list[str] = []
    for d in todo:
        if (time.monotonic() - t0) / 60 > a.max_minutes or calls > a.max_calls:
            log(f"시간·호출 한도로 멈춤 (호출 {calls}회). 다음 실행 때 이어서 받습니다.")
            break
        if d.weekday() == 6 and d.isoformat() in state["done"]:
            continue
        try:
            if not state["lclsf"]:
                rows = day_rows(d, key, None)
                codes = sorted({str(r.get("gds_lclsf_cd")) for r in rows if which_fruit(r)})
                if codes:
                    state["lclsf"] = codes
                    log("과일 대분류 코드:", codes)
            else:
                rows = [r for c in state["lclsf"] for r in day_rows(d, key, c)]
        except RuntimeError as e:
            log(f"{d} 실패: {e}")
            errors.append(f"{d}: {e}")
            continue
        agg = aggregate(rows, names)
        ds = d.isoformat()
        for fid, s in series.items():
            if fid in agg:
                kg, amt, var = agg[fid]
                s[ds] = [ds, kg, amt, var]
            else:
                s.pop(ds, None)
        state["done"][ds] = len(rows)
        n_new += 1
        log(f"{ds}: 행 {len(rows)}, 과일 {', '.join(f'{k} {v[0]/1000:.1f}t' for k, v in agg.items()) or '없음'}")

    meta = {"fetched_at": dt.datetime.now(KST).isoformat(timespec="minutes"), "market": "서울가락(110001)",
            "source": "한국농수산식품유통공사 전국 공영도매시장 정산정보 (공공데이터포털 15141809)", "fruits": []}
    for f in CFG["fruits"]:
        rows = sorted(series[f["id"]].values())
        wjson(OUT / f"{f['id']}.json", {"id": f["id"], "name": f["name"], "box_kg": f["box_kg"], "rows": rows})
        meta["fruits"].append({"id": f["id"], "name": f["name"], "box_kg": f["box_kg"], "days": len(rows),
                               "first": rows[0][0] if rows else None, "last": rows[-1][0] if rows else None})
    wjson(OUT / "meta.json", meta, compact=False)
    wjson(OUT / "_state.json", state)
    wjson(OUT / "_names.json", names, compact=False)
    log(f"끝: {n_new}일 처리, API 호출 {calls}회")
    last = max((m["last"] for m in meta["fruits"] if m["last"]), default=None)
    ok = n_new > 0 or not errors
    record("price", ok, (f"{n_new}일 받음, 호출 {calls}회" + (f", 실패 {len(errors)}일: {errors[-1]}" if errors else "")),
           enabled=True, data_end=last, calls=calls, days=n_new)


if __name__ == "__main__":
    main()
