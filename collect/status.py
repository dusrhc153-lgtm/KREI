"""수집 결과를 data/status.json 에 남깁니다 (관리자 화면이 읽음). 비밀 값은 절대 넣지 않습니다."""
import datetime as dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "data" / "status.json"
KST = dt.timezone(dt.timedelta(hours=9))


def config() -> dict:
    p = ROOT / "config" / "sources.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def record(source: str, ok: bool, message: str, **extra):
    s = json.loads(P.read_text(encoding="utf-8")) if P.exists() else {}
    now = dt.datetime.now(KST).isoformat(timespec="minutes")
    e = s.get(source, {})
    e.update({"last_run": now, "ok": ok, "message": message[:300], **extra})
    if ok:
        e["last_ok"] = now
    s[source] = e
    P.parent.mkdir(parents=True, exist_ok=True)
    P.write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
