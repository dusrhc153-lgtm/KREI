"""매일 아침 휴대폰으로 시세 알림을 보냅니다 (웹 푸시).

- 알림 받을 기기는 GitHub Secrets의 PUSH_SUB_1 ~ PUSH_SUB_8 에 하나씩 들어 있습니다(앱에서 '알림 받기'를 누르면 생김).
- 보내는 내용은 data/widget.json(아이폰 위젯과 같은 요약)에서, 기기마다 고른 품목만 뽑습니다.
- VAPID_PRIVATE_KEY 는 관리자 메뉴의 '알림 준비'가 만들어 Secrets에 넣습니다.
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from status import record  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
WIDGET = ROOT / "data" / "widget.json"
REPO = os.environ.get("GITHUB_REPOSITORY", "dusrhc153-lgtm/KREI-FAIOS")
SLOTS = 8  # 휴대폰 최대 8대 (관리자 메뉴가 PUSH_SUB_1~8 칸을 채움)
SITE = f"https://{REPO.split('/')[0].lower()}.github.io/{REPO.split('/')[1]}/"


def norm(s):
    return re.sub(r"\s+", "", s or "")


def pick(items, wanted):
    if not wanted:
        return [x for x in items if not x["v"]]
    out = []
    for q in wanted:
        n = norm(q)
        hit = next((x for x in items if norm(x["name"]) == n), None) or next((x for x in items if norm(x["short"]) == n), None) \
            or next((x for x in items if n in norm(x["name"])), None)
        if hit and hit not in out:
            out.append(hit)
    return out or [x for x in items if not x["v"]]


def arrow(v):
    if v is None:
        return "–"
    return ("▲" if v > 0 else "▼" if v < 0 else "") + (f"{abs(v):.1f}" if abs(v) < 10 else f"{abs(v):.0f}") + "%"


def message(data, wanted, fields=None):
    fields = {"py": True, "pn": True, "vol": False, **(fields or {})}
    if not data:
        return {"title": "KREI FAIOS (테스트)", "body": "알림이 잘 연결됐습니다. 가격 인증키를 넣으면 매일 아침 이 자리에 시세가 옵니다.", "url": SITE}
    rows = pick(data["items"], wanted)[:6]
    d = data["updated"]
    def line(x):
        parts = [f"{x['name']} {x['p']:,}원"]
        if fields["py"]:
            parts.append(f"전년 {arrow(x['py'])}")
        if fields["pn"]:
            parts.append(f"평년 {arrow(x['pn'])}")
        if fields["vol"] and x.get("t") is not None:
            parts.append(f"{x['t']:,.0f}톤")
        return " · ".join(parts)
    body = "\n".join(line(x) for x in rows)
    return {"title": f"가락시장 {int(d[5:7])}.{int(d[8:])} · 이번 주 평균(원/kg)", "body": body, "url": SITE}


def main():
    priv = (os.environ.get("VAPID_PRIVATE_KEY") or "").strip()
    subs = {f"PUSH_SUB_{i}": os.environ[f"PUSH_SUB_{i}"] for i in range(1, SLOTS + 1) if os.environ.get(f"PUSH_SUB_{i}", "").strip()}
    if not priv or not subs:
        msg = "알림 준비 전(VAPID 키 없음)" if not priv else "알림 받는 기기가 없습니다"
        print(msg)
        record("push", True, msg, devices=len(subs))
        return
    from pywebpush import WebPushException, webpush

    data = json.loads(WIDGET.read_text("utf-8")) if WIDGET.exists() else None
    # 예약 실행이면 그 시각(KST)에 켜 둔 기기에만, 수동 실행(지금 보내기)이면 모두에게
    hour = {"0 22 * * *": 7, "0 5 * * *": 14}.get(os.environ.get("SCHEDULE", ""))
    sent, gone, fails = 0, [], []
    for name, raw in sorted(subs.items()):
        try:
            sub = json.loads(raw)
            if hour is not None and hour not in (sub.get("times") or [7]):
                print(f"{name} ({sub.get('name', '')}): {hour}시는 꺼 둠")
                continue
            payload = message(data, sub.get("items") or [], sub.get("fields"))
            webpush(subscription_info=sub["s"], data=json.dumps(payload, ensure_ascii=False), vapid_private_key=priv,
                    vapid_claims={"sub": "https://" + SITE.split("/")[2]}, ttl=12 * 3600)
            sent += 1
            print(f"{name} ({sub.get('name', '')}): 보냄")
        except WebPushException as e:
            code = getattr(e.response, "status_code", None)
            if code in (404, 410):
                gone.append(name)
                print(f"{name}: 이 기기는 알림을 끊었습니다. 관리자 메뉴에서 지워 주세요.")
            else:
                fails.append(f"{name}: {code} {e}")
                print(f"{name}: 실패 {code} {e}")
        except Exception as e:  # 한 기기가 실패해도 나머지는 계속
            fails.append(f"{name}: {e}")
            print(f"{name}: 실패 {e}")
    record("push", not fails, f"{sent}대 보냄" + (f", 끊긴 기기 {len(gone)}" if gone else "") + (f", 실패 {len(fails)}" if fails else ""),
           enabled=True, devices=len(subs), sent=sent, gone=gone)


if __name__ == "__main__":
    main()
