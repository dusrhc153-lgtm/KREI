# -*- coding: utf-8 -*-
"""
기상청 API허브에서 종관(ASOS)·방재(AWS) 일자료를 전국 전 지점 받아 지점별 CSV로 쌓는다.

  python collect/weather/fetch_weather.py                     # 빠진 날 + 최근 3일 다시 받기
  python collect/weather/fetch_weather.py --start 2015-01-01   # 과거 자료 채우기 (MAX_DAYS 만큼씩)
  python collect/weather/fetch_weather.py --probe              # 접속·자료 모양만 확인 (저장 안 함)

필요: 환경변수 KMA_API_KEY (기상청 API허브 authKey, GitHub Secrets 에 저장)
표준 라이브러리만 사용 (설치할 패키지 없음).

저장
  data/weather/asos/<지점번호>.csv   ASOS 일자료 (date 오름차순)
  data/weather/aws/<지점번호>.csv    AWS 일자료
  data/weather/stations.json         지점 목록 (번호·이름·위경도·고도·관측망)
  data/weather/done.json             이미 받은 날짜 (관측망별)

API (기상청 API허브, https://apihub.kma.go.kr/api/typ01/url/)
  kma_sfcdd3.php  : ASOS 일자료 기간조회. stn=0 이면 전 지점. 공백 구분 고정 열.
  sfc_aws_day.php : AWS 일자료(요소별). obs=ta_max|ta_min|rn_day|ws_max|ws_ins_max ...
                    줄 모양: YYYYMMDD STN LON LAT HT 값 지점이름
  awsh.php        : AWS 매시 자료. 일평균 기온·습도·풍속은 1~24시 평균(18시간 이상일 때)으로 계산.
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DATA = os.path.join(ROOT, 'data', 'weather')
BASE = 'https://apihub.kma.go.kr/api/typ01/url/'
KST = dt.timezone(dt.timedelta(hours=9))

# ── ASOS (kma_sfcdd3) 열 번호 → 저장 열 ───────────────────────────
#   0 TM, 1 STN, 2 WS_AVG, 5 WS_MAX, 8 WS_INS, 10 TA_AVG, 11 TA_MAX, 13 TA_MIN, 15 TD_AVG,
#   16 TS_AVG, 17 TG_MIN, 18 HM_AVG, 19 HM_MIN, 22 EV_S, 25 PA_AVG, 31 CA_TOT, 32 SS_DAY,
#   33 SS_DUR, 35 SI_DAY, 38 RN_DAY, 40 RN_DUR
ASOS_COLS = [
    ('tavg', 10), ('tmax', 11), ('tmin', 13), ('rain', 38), ('sunshine', 32), ('solar', 35),
    ('rh', 18), ('rh_min', 19), ('ws', 2), ('ws_max', 5), ('ws_ins', 8), ('td', 15),
    ('ts', 16), ('tg_min', 17), ('pa', 25), ('evap', 22), ('cloud', 31), ('rain_dur', 40),
]
ASOS_FIELDS = ['date'] + [k for k, _ in ASOS_COLS]

# ── AWS ─────────────────────────────────────────────────────────
AWS_DAY_OBS = [('tmax', 'ta_max'), ('tmin', 'ta_min'), ('rain', 'rn_day'),
               ('ws_max', 'ws_max'), ('ws_ins', 'ws_ins_max')]
AWS_HOURLY = [('tavg', 2, -50, 50), ('ws', 4, 0, 70), ('rh', 7, 0, 100)]   # awsh.php 열: TM STN TA WD WS RN_DAY RN_HR1 HM PA PS
AWS_FIELDS = ['date', 'tavg', 'tmax', 'tmin', 'rain', 'rh', 'ws', 'ws_max', 'ws_ins']
MIN_HOURS = 18

# ASOS 지점 이름 (응답에 이름이 없어 기본값으로 둠. AWS 응답 이름이 있으면 그쪽을 씀)
ASOS_NAMES = {'90': '속초', '93': '북춘천', '95': '철원', '98': '동두천', '99': '파주', '100': '대관령', '101': '춘천', '102': '백령도', '104': '북강릉', '105': '강릉', '106': '동해', '108': '서울', '112': '인천', '114': '원주', '115': '울릉도', '119': '수원', '121': '영월', '127': '충주', '129': '서산', '130': '울진', '131': '청주', '133': '대전', '135': '추풍령', '136': '안동', '137': '상주', '138': '포항', '140': '군산', '143': '대구', '146': '전주', '152': '울산', '155': '창원', '156': '광주', '159': '부산', '162': '통영', '165': '목포', '168': '여수', '169': '흑산도', '170': '완도', '172': '고창', '174': '순천', '175': '진도', '177': '홍성', '184': '제주', '185': '고산', '188': '성산', '189': '서귀포', '192': '진주', '201': '강화', '202': '양평', '203': '이천', '211': '인제', '212': '홍천', '216': '태백', '217': '정선군', '221': '제천', '226': '보은', '232': '천안', '235': '보령', '236': '부여', '238': '금산', '239': '세종', '243': '부안', '244': '임실', '245': '정읍', '247': '남원', '248': '장수', '251': '고창군', '252': '영광군', '253': '김해시', '254': '순창군', '255': '북창원', '257': '양산시', '258': '보성군', '259': '강진군', '260': '장흥', '261': '해남', '262': '고흥', '263': '의령군', '264': '함양군', '266': '광양시', '268': '진도군', '271': '봉화', '272': '영주', '273': '문경', '276': '청송군', '277': '영덕', '278': '의성', '279': '구미', '281': '영천', '283': '경주시', '284': '거창', '285': '합천', '288': '밀양', '289': '산청', '294': '거제', '295': '남해'}

CALLS = {'n': 0}


def log(*a):
    print(*a, flush=True)


# ── 호출 ────────────────────────────────────────────────────────
def kma(endpoint, params, tries=4):
    key = os.environ.get('KMA_API_KEY', '').strip()
    if not key:
        sys.exit('환경변수 KMA_API_KEY 가 없습니다. (저장소 Settings › Secrets › Actions 에 등록)')
    url = BASE + endpoint + '?' + urllib.parse.urlencode({**params, 'help': 0, 'authKey': key})
    last = ''
    for i in range(tries):
        if i:
            time.sleep((5, 20, 60)[min(i - 1, 2)])
        CALLS['n'] += 1
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                text = r.read().decode('euc-kr', errors='replace')
            if text.lstrip().startswith('{'):   # 오류는 JSON 으로 옴 (예: 인증키 오류, 호출 한도)
                try:
                    msg = json.loads(text).get('result', {}).get('message', text[:100])
                except ValueError:
                    msg = text[:100]
                raise SystemExit(f'{endpoint}: 기상청 API허브 오류 - {msg}')
            return text
        except Exception as e:  # 오류 메시지에 키가 든 URL 이 섞일 수 있어 종류만 남김
            last = e.__class__.__name__
    raise RuntimeError(f'{endpoint} 호출 실패 ({tries}번): {last}')


def rows(text):
    return [l.split() for l in text.splitlines() if l.strip() and not l.lstrip().startswith('#')]


def num(s, lo=-80.0, hi=None):
    try:
        v = float(s)
    except (TypeError, ValueError):
        return None
    if v <= -9 or v < lo or (hi is not None and v > hi):
        return None
    return v


def ymd(d):
    return d.strftime('%Y%m%d')


def iso(s8):
    return f'{s8[:4]}-{s8[4:6]}-{s8[6:8]}'


# ── ASOS ────────────────────────────────────────────────────────
def parse_asos(text):
    """→ {stn: {date: {col: val}}}"""
    out = {}
    for t in rows(text):
        if len(t) < 41 or not (t[0].isdigit() and len(t[0]) >= 8):
            continue
        d, stn = iso(t[0][:8]), t[1]
        rec = {}
        for k, i in ASOS_COLS:
            lo = 0 if k in ('rain', 'sunshine', 'solar', 'rh', 'rh_min', 'ws', 'ws_max', 'ws_ins',
                            'evap', 'cloud', 'rain_dur') else -60
            rec[k] = num(t[i], lo=lo)
        # 강수 -9.0 은 '강수 없음'으로 오는 경우가 많음 → 기온이 있으면 0
        if rec['rain'] is None and rec['tmax'] is not None:
            try:
                if float(t[38]) == -9.0:
                    rec['rain'] = 0.0
            except ValueError:
                pass
        out.setdefault(stn, {})[d] = rec
    return out


def fetch_asos(d1, d2):
    """d1~d2 전 지점. 한 번에 기간조회, 비면 하루씩."""
    res = parse_asos(kma('kma_sfcdd3.php', {'tm1': ymd(d1), 'tm2': ymd(d2), 'stn': 0, 'disp': 0}))
    days = {d for v in res.values() for d in v}
    if d1 != d2 and len(days) < (d2 - d1).days + 1:
        res = {}
        d = d1
        while d <= d2:
            for stn, v in parse_asos(kma('kma_sfcdd3.php', {'tm1': ymd(d), 'tm2': ymd(d), 'stn': 0, 'disp': 0})).items():
                res.setdefault(stn, {}).update(v)
            d += dt.timedelta(days=1)
    return res


# ── AWS ─────────────────────────────────────────────────────────
def fetch_aws_day(day, meta, hourly=True):
    """하루 전 지점 → {stn: {col: val}}"""
    D = ymd(day)
    out = {}
    for col, obs in AWS_DAY_OBS:
        for t in rows(kma('sfc_aws_day.php', {'tm1': D, 'tm2': D, 'obs': obs, 'stn': 0, 'disp': 0})):
            if len(t) < 6 or not t[0][:8].isdigit():
                continue
            stn = t[1]
            try:
                meta.setdefault(stn, {}).update(lon=float(t[2]), lat=float(t[3]), ht=float(t[4]))
                if len(t) >= 7:
                    meta[stn]['name'] = ' '.join(t[6:])
            except ValueError:
                pass
            lo = 0 if col in ('rain', 'ws_max', 'ws_ins') else -60
            out.setdefault(stn, {})[col] = num(t[5], lo=lo)
    if hourly:
        base = dt.datetime(day.year, day.month, day.day)
        tms = [(base + dt.timedelta(hours=h)).strftime('%Y%m%d%H00') for h in range(1, 25)]
        with ThreadPoolExecutor(max_workers=6) as ex:
            texts = list(ex.map(lambda tm: kma('awsh.php', {'tm': tm, 'stn': 0}), tms))
        acc = {}
        for tx in texts:
            for t in rows(tx):
                if len(t) < 8:
                    continue
                a = acc.setdefault(t[1], {k: [] for k, *_ in AWS_HOURLY})
                for k, i, lo, hi in AWS_HOURLY:
                    v = num(t[i], lo=lo, hi=hi)
                    if v is not None:
                        a[k].append(v)
        for stn, a in acc.items():
            for k, xs in a.items():
                out.setdefault(stn, {})[k] = round(sum(xs) / len(xs), 1) if len(xs) >= MIN_HOURS else None
    return out


# ── 저장 ────────────────────────────────────────────────────────
def merge_station(path, fields, new):
    """new: {date: {col: val}} 를 기존 CSV 에 덮어써 병합"""
    old = {}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            for r in csv.DictReader(f):
                old[r['date']] = r
    for d, rec in new.items():
        row = {'date': d}
        for k in fields[1:]:
            v = rec.get(k)
            row[k] = '' if v is None else (f'{v:.1f}' if isinstance(v, float) else str(v))
        if all(row[k] == '' for k in fields[1:]):
            continue
        old[d] = row
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        w.writeheader()
        for d in sorted(old):
            w.writerow({k: old[d].get(k, '') for k in fields})


def load_json(path, default):
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    return default


def save_json(path, obj, compact=False):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=None if compact else 1, sort_keys=True)


def daterange(d1, d2):
    d = d1
    while d <= d2:
        yield d
        d += dt.timedelta(days=1)


# ── 메인 ────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--start', help='이 날짜부터 빠진 날을 채움 (YYYY-MM-DD). 없으면 done.json 의 첫 날 또는 30일 전')
    ap.add_argument('--end', help='마지막 날 (기본: 어제)')
    ap.add_argument('--max-days', type=int, default=int(os.environ.get('MAX_DAYS', 40)),
                    help='한 번 실행에 받을 최대 일수 (관측망별)')
    ap.add_argument('--refresh', type=int, default=3, help='최근 며칠은 늘 다시 받음 (자료 정정 반영)')
    ap.add_argument('--network', choices=['asos', 'aws', 'all'], default='all')
    ap.add_argument('--no-hourly', action='store_true', help='AWS 일평균(기온·습도·풍속) 계산 생략 → 호출 24회/일 절약')
    ap.add_argument('--probe', action='store_true')
    a = ap.parse_args()

    yesterday = dt.datetime.now(KST).date() - dt.timedelta(days=1)
    end = dt.date.fromisoformat(a.end) if a.end else yesterday

    if a.probe:
        D = ymd(end)
        tx = kma('kma_sfcdd3.php', {'tm1': D, 'tm2': D, 'stn': 0, 'disp': 0})
        r = rows(tx)
        log(f'ASOS {D}: {len(r)}줄, 열 {len(r[0]) if r else 0}개')
        for l in r[:2]:
            log('  ', ' '.join(l)[:200])
        for _, obs in AWS_DAY_OBS:
            r = rows(kma('sfc_aws_day.php', {'tm1': D, 'tm2': D, 'obs': obs, 'stn': 0, 'disp': 0}))
            log(f'AWS {obs}: {len(r)}줄  예: {" ".join(r[0])[:120] if r else "-"}')
        r = rows(kma('awsh.php', {'tm': D + '1500', 'stn': 0}))
        log(f'AWS 매시 15시: {len(r)}줄  예: {" ".join(r[0])[:120] if r else "-"}')
        return

    os.makedirs(os.path.join(DATA, 'asos'), exist_ok=True)
    os.makedirs(os.path.join(DATA, 'aws'), exist_ok=True)
    done_path = os.path.join(DATA, 'done.json')
    st_path = os.path.join(DATA, 'stations.json')
    done = load_json(done_path, {'asos': [], 'aws': []})
    stations = load_json(st_path, {'asos': {}, 'aws': {}})
    meta = {}

    nets = ['asos', 'aws'] if a.network == 'all' else [a.network]
    for net in nets:
        have = set(done.get(net, []))
        if a.start:                       # 채울 시작일은 저장해 두고 매일 실행 때 조금씩 과거로 채움
            done[net + '_start'] = a.start
        if done.get(net + '_start'):
            start = dt.date.fromisoformat(done[net + '_start'])
        elif have:
            start = dt.date.fromisoformat(min(have))
        else:
            start = end - dt.timedelta(days=30)
        recent = {end - dt.timedelta(days=i) for i in range(a.refresh)}
        need = [d for d in daterange(start, end) if d.isoformat() not in have or d in recent]
        # 최근 날짜 먼저, 그다음 과거를 최신→과거 순으로 (끊겨도 최근 자료는 확보)
        need = sorted(need, reverse=True)[:a.max_days]
        if not need:
            log(f'[{net}] 받을 날짜 없음')
            continue
        log(f'[{net}] {len(need)}일 받기: {min(need)} ~ {max(need)}')

        if net == 'asos':
            # 연속 구간을 최대 31일씩 묶어 기간조회
            need_sorted = sorted(need)
            chunks, s = [], need_sorted[0]
            prev = s
            for d in need_sorted[1:] + [None]:
                if d is None or (d - prev).days != 1 or (d - s).days >= 31:
                    chunks.append((s, prev))
                    s = d
                prev = d
            got = {}
            for c1, c2 in chunks:
                for stn, v in fetch_asos(c1, c2).items():
                    got.setdefault(stn, {}).update(v)
                log(f'  ASOS {c1}~{c2} 완료 (누적 호출 {CALLS["n"]})')
            for stn, v in got.items():
                merge_station(os.path.join(DATA, 'asos', f'{stn}.csv'), ASOS_FIELDS, v)
                stations['asos'].setdefault(stn, {})
            fetched = {d for v in got.values() for d in v}
        else:
            got_days = {}
            for d in sorted(need):
                try:
                    got_days[d.isoformat()] = fetch_aws_day(d, meta, hourly=not a.no_hourly)
                    log(f'  AWS {d} {len(got_days[d.isoformat()])}지점 (누적 호출 {CALLS["n"]})')
                except RuntimeError as e:
                    log(f'  AWS {d} 실패: {e}')
            per_stn = {}
            for d, v in got_days.items():
                for stn, rec in v.items():
                    per_stn.setdefault(stn, {})[d] = rec
            for stn, v in per_stn.items():
                merge_station(os.path.join(DATA, 'aws', f'{stn}.csv'), AWS_FIELDS, v)
            fetched = {d for d, v in got_days.items() if len(v) > 50}
        done[net] = sorted(have | fetched)
        save_json(done_path, done, compact=True)

    # 지점 정보: AWS 응답의 위경도·이름. ASOS 지점도 같은 번호로 AWS 목록에 있음.
    for stn, m in meta.items():
        stations['aws'].setdefault(stn, {}).update(m)
        stations['aws'][stn].setdefault('name', stn)
    for stn in list(stations['asos']):
        stations['asos'][stn].setdefault('name', ASOS_NAMES.get(stn, stn))
        if stn in stations['aws']:
            stations['asos'][stn].update(stations['aws'][stn])
    # 각 지점 자료 기간
    for net in ('asos', 'aws'):
        for stn in stations[net]:
            p = os.path.join(DATA, net, f'{stn}.csv')
            if os.path.exists(p):
                with open(p, encoding='utf-8') as f:
                    ds = [l.split(',', 1)[0] for l in f.read().splitlines()[1:]]
                if ds:
                    stations[net][stn].update(first=ds[0], last=ds[-1])
    stations['updated'] = dt.datetime.now(KST).strftime('%Y-%m-%d %H:%M')
    save_json(st_path, stations)
    log(f'끝. 총 호출 {CALLS["n"]}회')


if __name__ == '__main__':
    main()
