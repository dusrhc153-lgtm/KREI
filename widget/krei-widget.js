// KREI FAIOS 시세 위젯 (Scriptable용) — 가락시장 이번 주 과일 가격과 전년·평년 비교
// 설치: 아이폰에 Scriptable 앱 → + → 이 내용 전체 붙여 넣기 → 이름 "과수 시세"
// 위젯의 Parameter 칸에 보고 싶은 품목을 쉼표로 적습니다. 예) 사과, 배 신고, 홍로, 샤인머스캣
// 비워 두면 6개 품목 전체를 보여 줍니다.
const SITE = "https://dusrhc153-lgtm.github.io/KREI-FAIOS/";
const URL = SITE + "data/widget.json";
const UP = new Color("#f04452"), DOWN = new Color("#3182f6"), SUB = Color.dynamic(new Color("#6b7684"), new Color("#9aa4b2"));
const TEXT = Color.dynamic(new Color("#191f28"), new Color("#f2f4f6")), BG = Color.dynamic(Color.white(), new Color("#17171c"));

const fam = config.widgetFamily || "medium";
const lock = fam.startsWith("accessory");
const data = await load();
const picked = pick(data.items, (args.widgetParameter || "").trim());
const w = lock ? lockWidget(fam, picked, data) : homeWidget(fam, picked, data);
w.url = SITE;
w.refreshAfterDate = new Date(Date.now() + 3 * 3600e3);
if (config.runsInWidget) Script.setWidget(w); else await w.presentMedium();
Script.complete();

async function load() {
  const fm = FileManager.local(), path = fm.joinPath(fm.cacheDirectory(), "krei-widget.json");
  try {
    const r = new Request(URL); r.timeoutInterval = 15;
    const j = await r.loadJSON();
    if (j && j.items) { fm.writeString(path, JSON.stringify(j)); return j; }
  } catch (e) {}
  if (fm.fileExists(path)) { const j = JSON.parse(fm.readString(path)); j.stale = true; return j; }
  return SAMPLE();
}
function pick(items, param) {
  if (!param) return items.filter(x => !x.v);
  const out = [];
  for (const q of param.split(/[,，\n]/).map(s => s.trim()).filter(Boolean)) {
    const n = q.replace(/\s+/g, "");
    const hit = items.find(x => x.name.replace(/\s+/g, "") === n) || items.find(x => x.short.replace(/\s+/g, "") === n)
      || items.find(x => x.name.replace(/\s+/g, "").includes(n));
    if (hit && !out.includes(hit)) out.push(hit);
  }
  return out.length ? out : items.filter(x => !x.v);
}
function fmt(n) { return n == null ? "–" : Math.round(n).toLocaleString("ko-KR"); }
function arrow(v) { return v == null ? "–" : (v > 0 ? "▲" : v < 0 ? "▼" : "") + Math.abs(v).toFixed(Math.abs(v) < 10 ? 1 : 0) + "%"; }
function tone(v) { return v == null || v === 0 ? SUB : v > 0 ? UP : DOWN; }
function day(s) { return s ? `${+s.slice(5, 7)}.${+s.slice(8)}` : ""; }

function lockWidget(fam, items, data) {
  const w = new ListWidget();
  const a = items[0];
  if (fam === "accessoryInline") {
    w.addText(a ? `${a.short} ${fmt(a.p)}원 전년${arrow(a.py)}` : "과수 시세 자료 없음");
    return w;
  }
  if (fam === "accessoryCircular") {
    w.addAccessoryWidgetBackground = true;
    const s = w.addStack(); s.layoutVertically(); s.centerAlignContent();
    for (const [t, f] of [[a ? a.short.slice(0, 3) : "과수", 10], [a ? (a.p / 1000).toFixed(1) + "천" : "–", 14], [a ? arrow(a.py) : "", 9]]) {
      const r = s.addStack(); r.addSpacer(); const x = r.addText(t); x.font = Font.semiboldSystemFont(f); x.minimumScaleFactor = .6; r.addSpacer();
    }
    return w;
  }
  // accessoryRectangular: 세 줄
  const head = w.addText(`${data.sample ? "예시" : "가락 " + day(data.updated)} · 원/kg · 전년비`);
  head.font = Font.mediumSystemFont(10); head.textOpacity = .7;
  for (const x of items.slice(0, 3)) {
    const r = w.addStack(); r.centerAlignContent();
    const n = r.addText(x.short); n.font = Font.mediumSystemFont(13); n.lineLimit = 1; n.minimumScaleFactor = .7;
    r.addSpacer(4);
    const p = r.addText(fmt(x.p)); p.font = Font.boldSystemFont(13);
    r.addSpacer(4);
    const c = r.addText(arrow(x.py)); c.font = Font.systemFont(11);
  }
  return w;
}

function homeWidget(fam, items, data) {
  const w = new ListWidget(); w.backgroundColor = BG; w.setPadding(12, 14, 12, 14);
  const max = fam === "small" ? 3 : fam === "medium" ? 6 : 12;
  const h = w.addStack(); h.centerAlignContent();
  const t = h.addText("KREI FAIOS"); t.font = Font.boldSystemFont(13); t.textColor = TEXT;
  h.addSpacer();
  const d = h.addText(`${day(data.updated)}까지${data.sample ? " · 예시" : data.stale ? " · 저장본" : ""}`); d.font = Font.systemFont(10); d.textColor = SUB;
  w.addSpacer(6);
  const list = items.slice(0, max), cols = fam === "small" ? 1 : 2;
  const grid = w.addStack(); grid.layoutHorizontally(); grid.spacing = 12;
  for (let c = 0; c < cols; c++) {
    const col = grid.addStack(); col.layoutVertically(); col.spacing = fam === "large" ? 9 : 5;
    for (const x of list.filter((_, i) => i % cols === c)) row(col, x, fam);
  }
  w.addSpacer();
  const f = w.addText(fam === "small" ? "원/kg · 전년비" : "원/kg · 이번 주 평균 · 전년·평년 대비");
  f.font = Font.systemFont(9); f.textColor = SUB;
  return w;
}
function row(col, x, fam) {
  const r = col.addStack(); r.layoutVertically();
  const a = r.addStack(); a.centerAlignContent();
  const n = a.addText(x.short); n.font = Font.mediumSystemFont(12); n.textColor = TEXT; n.lineLimit = 1; n.minimumScaleFactor = .7;
  a.addSpacer();
  if (fam !== "small" && x.w && x.w.length > 2) { a.addImage(spark(x.w, tone(x.py))).imageSize = new Size(36, 14); a.addSpacer(4); }
  const p = a.addText(fmt(x.p)); p.font = Font.boldSystemFont(14); p.textColor = TEXT;
  const b = r.addStack(); b.addSpacer();
  const y = b.addText("전년 " + arrow(x.py)); y.font = Font.semiboldSystemFont(10); y.textColor = tone(x.py);
  if (fam !== "small") { b.addSpacer(6); const z = b.addText("평년 " + arrow(x.pn)); z.font = Font.semiboldSystemFont(10); z.textColor = tone(x.pn); }
}
function spark(v, color) {
  v = v.filter(x => x > 0); const W = 72, H = 28, ctx = new DrawContext();
  ctx.size = new Size(W, H); ctx.opaque = false; ctx.respectScreenScale = true;
  if (v.length < 2) return ctx.getImage();
  const lo = Math.min(...v), hi = Math.max(...v), path = new Path();
  v.forEach((y, i) => { const pt = new Point(i * (W - 2) / (v.length - 1) + 1, H - 2 - (hi > lo ? (y - lo) / (hi - lo) : .5) * (H - 4));
    i ? path.addLine(pt) : path.move(pt); });
  ctx.addPath(path); ctx.setStrokeColor(color); ctx.setLineWidth(2); ctx.strokePath();
  return ctx.getImage();
}
function SAMPLE() {
  const m = (short, p, py, pn, v = "", name = short) => ({ short, name, v, p, py, pn, w: [] });
  return { sample: true, updated: null, items: [m("사과", 6562, -10.4, -3.8), m("배", 5661, 11.5, 27.5), m("포도", 19397, 23.1, 30.4),
    m("복숭아", 9963, 28.3, 37.2), m("감귤", 4075, 1.7, 6.8), m("단감", 3884, 12.9, 10.3)] };
}
