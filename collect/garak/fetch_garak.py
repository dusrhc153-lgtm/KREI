"""서울시농수산식품공사(가락시장) 오픈데이터: 법인별 경락가(dataid=data12)를 받아 data/garak/ 에 저장합니다.

인증: 공사에서 받은 아이디·비밀번호를 GitHub Secrets GARAK_ID, GARAK_PW 에 넣습니다(관리자 메뉴 → 인증키).
      비밀번호는 로그·파일 어디에도 남기지 않습니다.
호출: http://www.garak.co.kr/homepage/publicdata/dataJsonOpen.do
      ?id=&passwd=&dataid=data12&pagesize=&pageidx=&portal.templet=false&s_date=YYYYMMDD&s_bubin=&s_pummok=&s_sangi=
법인: 서울청과 11000101, 농협(공) 11000102, 중앙청과 11000103, 동부팜청과 11000104, 한국청과 11000105, 대아청과 11000106

처음 실행하면 응답 모양을 data/garak/_probe.json 에 남깁니다(값 예시와 필드 이름만, 인증 정보 없음).
받은 거래는 data/garak/<품목>/<YYYY-MM>.json 에 날짜별로 묶어 저장합니다:
  [품종, 등급, 법인, 산지, 인증구분, 단량, 수량, 금액(수량×경락가), 중량kg]
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from status import config, record  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "garak"
URL = "http://www.garak.co.kr/homepage/publicdata/dataJsonOpen.do"
KST = dt.timezone(dt.timedelta(hours=9))
BUBIN = {"11000101": "서울청과", "11000102": "농협", "11000103": "중앙청과", "11000104": "동부팜청과", "11000105": "한국청과", "11000106": "대아청과"}
FRUITS = {"apple": ["사과"], "pear": ["배"], "grape": ["포도"], "peach": ["복숭아"], "mandarin": ["감귤"], "sweetpers": ["단감"]}
PAGE = 1000
calls = 0
MAX_CALLS = int(os.environ.get("GARAK_MAX_CALLS") or 0)  # 0이면 제한 없음 (지난 기간 채우기는 하루 조회 한도를 나눠 씀)
LIMIT_FLAG = os.environ.get("GARAK_LIMIT_FLAG")  # 한도에 걸리면 이 파일을 만들어 워크플로가 다음 해로 넘어가지 않게 함


class LimitHit(RuntimeError):
    """공사 오픈데이터 하루 조회 건수 한도(ERROR_LIMIT_EXCEEDED) 또는 이번 실행의 호출 상한."""


def get(gid, gpw, date, bubin, pummok, page):
    global calls
    q = {"id": gid, "passwd": gpw, "dataid": "data12", "pagesize": PAGE, "pageidx": page, "portal.templet": "false",
         "s_date": date.strftime("%Y%m%d"), "s_bubin": bubin, "s_pummok": pummok, "s_sangi": ""}
    req = urllib.request.Request(URL + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "Mozilla/5.0 (KREI-FAIOS)"})
    last = None
    if MAX_CALLS and calls >= MAX_CALLS:
        raise LimitHit(f"이번 실행 호출 상한 {MAX_CALLS}회에 닿음")
    for i in range(3):
        try:
            calls += 1
            with urllib.request.urlopen(req, timeout=40) as r:
                raw = r.read()
            txt = None
            for enc in ("utf-8", "cp949"):
                try:
                    txt = raw.decode(enc)
                    break
                except UnicodeDecodeError:
                    pass
            txt = txt if txt is not None else raw.decode("utf-8", "replace")
            if "ERROR_LIMIT_EXCEEDED" in txt:
                msg = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", txt)).strip().replace(gpw, "***")
                raise LimitHit("공사 하루 조회 한도 초과: " + msg[:300])
            return txt
        except LimitHit:
            raise
        except Exception as e:  # 주소에 비밀번호가 있으니 오류 문구만 남김
            last = type(e).__name__ + ": " + str(getattr(e, "reason", "") or getattr(e, "code", ""))
            time.sleep(2 + 3 * i)
    raise RuntimeError(last)


def records(obj):
    """응답 안에서 PUMMOK 이 들어 있는 객체 목록을 찾아 돌려줍니다."""
    if isinstance(obj, list):
        if obj and all(isinstance(x, dict) for x in obj) and any("PUMMOK" in {k.upper() for k in x} for x in obj):
            return obj
        for x in obj:
            r = records(x)
            if r:
                return r
    elif isinstance(obj, dict):
        if "PUMMOK" in {k.upper() for k in obj}:
            return [obj]
        for v in obj.values():
            r = records(v)
            if r:
                return r
    return []


def shape(obj, depth=0):
    if depth > 4:
        return "…"
    if isinstance(obj, dict):
        return {k: shape(v, depth + 1) for k, v in list(obj.items())[:30]}
    if isinstance(obj, list):
        return [f"목록 {len(obj)}개", shape(obj[0], depth + 1)] if obj else []
    return obj if not isinstance(obj, str) or len(obj) < 80 else obj[:80] + "…"


def day_fetch(gid, gpw, date, pummok):
    out = []
    for code, name in BUBIN.items():
        seen = set()
        for page in range(1, 40):
            txt = get(gid, gpw, date, code, pummok, page)
            if "데이터가 없습니다" in txt or "LIST_COUNT: 0" in txt:
                break  # 이 법인은 그날 거래 없음
            try:
                rows = records(json.loads(txt))
            except json.JSONDecodeError:
                raise RuntimeError("JSON이 아닌 응답: " + txt.strip()[:120].replace(gpw, "***"))
            key = json.dumps(rows[:2], ensure_ascii=False)
            if not rows or key in seen:
                break
            seen.add(key)
            for r in rows:
                r = {k.upper(): v for k, v in r.items()}
                if str(r.get("PUMMOK") or "").strip() != pummok:
                    continue  # '배'로 찾으면 '배추'도 섞여 나오므로 품목명이 정확히 같은 것만
                r.setdefault("CORP_NM", name)
                out.append(r)
            if len(rows) < PAGE:
                break
    return out


def unit_kg(uun):
    m = re.search(r"([\d.]+)\s*(kg|g)", str(uun or ""), re.I)
    if not m:
        return None
    v = float(m.group(1))
    return v / 1000 if m.group(2).lower() == "g" else v


def grade_ok(g):
    G = config().get("garak_official", {}).get("grades") or ["상"]
    return any(str(g or "").strip().startswith(x) for x in G)


def compact(rows):
    """거래를 [품종, 등급, 법인, 산지, 인증구분, 단량, 수량합, 금액합, kg합] 묶음으로 줄입니다."""
    # kg당 값이 그날 가운데값의 6배를 넘거나 1/6 아래면 입력 오류로 보고 뺍니다
    per = []
    for r in rows:
        try:
            kg = unit_kg(r.get("UUN"))
            if kg:
                per.append(float(str(r.get("PPRICE") or 0).replace(",", "")) / kg)
        except ValueError:
            pass
    per.sort()
    med = per[len(per) // 2] if per else None
    g = {}
    for r in rows:
        if not grade_ok(r.get("DDD")):
            continue  # 게시하는 등급(기본 상)만 저장
        try:
            qty, price = float(r.get("QTY") or 0), float(str(r.get("PPRICE") or 0).replace(",", ""))
        except ValueError:
            continue
        if qty <= 0 or price <= 0:
            continue
        k = (str(r.get("PUMJONG") or "").strip(), str(r.get("DDD") or "").strip(), str(r.get("CORP_NM") or "").strip(),
             str(r.get("SSANGI") or "").strip(), str(r.get("INJUNG_GUBUN") or "").strip(), str(r.get("UUN") or "").strip())
        kg = unit_kg(k[5])
        if med and kg and not (med / 6 <= price / kg <= med * 6):
            continue
        a = g.setdefault(k, [0.0, 0.0, 0.0])
        a[0] += qty
        a[1] += qty * price
        a[2] += qty * kg if kg else 0
    return [[*k, round(v[0], 1), round(v[1]), round(v[2], 1)] for k, v in sorted(g.items(), key=lambda x: -x[1][1])]


def main():
    conf = config().get("garak_official", {})
    gid, gpw = os.environ.get("GARAK_ID", "").strip(), os.environ.get("GARAK_PW", "").strip()
    if not gid or not gpw:
        print("GARAK_ID / GARAK_PW 가 없어 공사 자료는 건너뜁니다. 관리자 메뉴에서 넣어 주세요.")
        record("garak_official", False, "아이디·비밀번호(GARAK_ID/GARAK_PW)가 없습니다")
        return
    if conf.get("enabled") is False:
        print("관리자 설정에서 공사 자료가 꺼져 있습니다.")
        record("garak_official", True, "꺼짐(관리자 설정)", enabled=False)
        return
    OUT.mkdir(parents=True, exist_ok=True)
    days = int(os.environ.get("GARAK_DAYS") or conf.get("recent_days", 7))
    today = dt.datetime.now(KST).date()
    probe_path = OUT / "_probe.json"

    # 1) 응답 모양 확인 (처음 한 번, 또는 파일이 없을 때)
    if not probe_path.exists():
        for back in range(1, 8):
            d = today - dt.timedelta(days=back)
            try:
                txt = get(gid, gpw, d, "11000101", "사과", 1)
            except RuntimeError as e:
                print(f"{d} 확인 실패: {e}")
                continue
            try:
                j = json.loads(txt)
                rows = records(j)
                probe = {"date": d.isoformat(), "json": True, "shape": shape(j), "fields": sorted({k for r in rows for k in r}), "sample": rows[:3]}
            except json.JSONDecodeError:
                probe = {"date": d.isoformat(), "json": False, "text": txt[:600]}
            raw = json.dumps(probe, ensure_ascii=False, indent=1)
            probe_path.write_text(raw.replace(gpw, "***").replace(f'"{gid}"', '"***"'), encoding="utf-8")
            print("응답 모양:", raw.replace(gpw, "***")[:1500])
            if probe.get("fields"):
                break

    # 2) 최근 며칠 받기 (또는 GARAK_FROM~GARAK_TO 지난 자료 채우기, 이미 받은 날은 건너뜀)
    n, fails = 0, []
    frm, to = os.environ.get("GARAK_FROM"), os.environ.get("GARAK_TO")
    only = [x for x in (os.environ.get("GARAK_FRUITS") or "").split(",") if x]
    fruits = {k: v for k, v in FRUITS.items() if not only or k in only}
    backfill = bool(frm)
    start = dt.date.fromisoformat(frm) if frm else today - dt.timedelta(days=days)
    end = dt.date.fromisoformat(to) if to else today
    t0, budget = time.monotonic(), float(os.environ.get("GARAK_MAX_MIN") or 330)
    dates = [start + dt.timedelta(days=i) for i in range((end - start).days + 1)]
    if backfill:
        dates.reverse()  # 최근 쪽부터 채움
        # 예전 실행으로 받은 날(달 파일에 있는 날)은 받은 것으로 치고, 달 파일은 게시 등급만 남깁니다
        cut = (today - dt.timedelta(days=3)).isoformat()
        for fid in fruits:
            if not (OUT / fid).is_dir():
                continue
            dp = OUT / fid / "_done.json"
            seen = set(json.loads(dp.read_text("utf-8"))) if dp.exists() else set()
            first = not dp.exists()
            for mp in sorted((OUT / fid).glob("20*.json")):
                raw = json.loads(mp.read_text("utf-8"))
                if first:
                    seen |= {k for k in raw if k < cut}
                m = {k: [r for r in v if grade_ok(r[1])] for k, v in raw.items()}
                m = {k: v for k, v in m.items() if v}
                if m:
                    mp.write_text(json.dumps(dict(sorted(m.items())), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                else:
                    mp.unlink()
            if seen:
                dp.write_text(json.dumps(sorted(seen)), encoding="utf-8")
    stop = None
    for d in dates:
        if stop:
            break
        if (time.monotonic() - t0) / 60 > budget:
            print(f"시간 한도로 멈춤. 다음 실행 때 이어서 받습니다. (호출 {calls}회)")
            break
        for fid, names in fruits.items():
            mp = OUT / fid / f"{d:%Y-%m}.json"
            dp = OUT / fid / "_done.json"
            done = set(json.loads(dp.read_text("utf-8"))) if dp.exists() else set()
            if backfill and d.isoformat() in done:
                continue
            try:
                rows = [r for nm in names for r in day_fetch(gid, gpw, d, nm)]
            except LimitHit as e:
                stop = str(e)
                print(f"멈춤 ({d} {fid}): {stop} (이번 실행 호출 {calls}회)")
                if LIMIT_FLAG:
                    Path(LIMIT_FLAG).write_text(stop, encoding="utf-8")
                break
            except RuntimeError as e:
                fails.append(f"{d} {fid}: {e}")
                print(fails[-1])
                continue
            mp.parent.mkdir(parents=True, exist_ok=True)
            month = json.loads(mp.read_text("utf-8")) if mp.exists() else {}
            month = {k: [r for r in v if grade_ok(r[1])] for k, v in month.items()}
            month = {k: v for k, v in month.items() if v}
            if rows:
                month[d.isoformat()] = compact(rows)
            else:
                month.pop(d.isoformat(), None)
            if month:
                mp.write_text(json.dumps(dict(sorted(month.items())), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            elif mp.exists():
                mp.unlink()
            if d < today - dt.timedelta(days=3):  # 지난 날은 다시 받을 필요 없음(정산이 끝남)
                done.add(d.isoformat())
                dp.write_text(json.dumps(sorted(done)), encoding="utf-8")
            n += len(rows)
            print(f"{d} {fid}: {len(rows)}건")
    print(f"이번 실행 호출 {calls}회")
    record("garak_official", not fails or n > 0, f"거래 {n}건, 호출 {calls}회" + (f", 실패 {len(fails)}: {fails[-1]}" if fails else ""),
           enabled=True, rows=n, calls=calls)


if __name__ == "__main__":
    main()
