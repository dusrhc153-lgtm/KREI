/* 관리자 화면: 자료원 상태·켜기/끄기, 인증키(GitHub Secrets), 수집 실행, 검색어 설정.
   비밀 값은 이 파일·저장소·브라우저 어디에도 저장하지 않습니다. GitHub 토큰만 원하면 이 기기에 기억합니다. */
{
  const { FRUITS, IMG, esc, toast, isSample } = window.FD;
  const $ = id => document.getElementById(id);
  const API = "https://api.github.com";
  const TK = "fd-admin-token", RP = "fd-admin-repo";
  const SOURCES = [
    { id: "price", name: "가락시장 가격·거래량", sub: "aT 전국 공영도매시장 정산정보 (공공데이터포털)", secrets: ["DATA_GO_KR_KEY"] },
    { id: "news", name: "과일 뉴스", sub: "구글 뉴스 RSS(키 없음) · 네이버 키는 선택", secrets: ["NAVER_CLIENT_ID", "NAVER_CLIENT_SECRET"] },
    { id: "garak_official", name: "공사 공식 반입량·등급별 시세", sub: "서울시농수산식품공사 (연결 준비 중)", secrets: ["GARAK_ID", "GARAK_PW"], soon: true },
    { id: "weather", name: "기상청 관측자료", sub: "기상청 API허브 (준비 중)", secrets: ["KMA_API_KEY"], soon: true },
  ];
  const SECRETS = {
    DATA_GO_KR_KEY: ["공공데이터포털 인증키", "https://www.data.go.kr/data/15141809/openapi.do"],
    NAVER_CLIENT_ID: ["네이버 Client ID", "https://developers.naver.com/apps/#/register"],
    NAVER_CLIENT_SECRET: ["네이버 Client Secret", "https://developers.naver.com/apps/#/list"],
    GARAK_ID: ["가락시장 공사 오픈API 아이디", "https://www.data.go.kr/data/15076025/openapi.do"],
    GARAK_PW: ["가락시장 공사 오픈API 인증번호", "https://www.data.go.kr/data/15076025/openapi.do"],
    KMA_API_KEY: ["기상청 API허브 키", "https://apihub.kma.go.kr/"],
  };
  let token = "", repo = "", info = null, cfg = null, cfgSha = null, status = {}, secretsSet = null, dirty = false;

  const store = {
    get(k) { try { return sessionStorage.getItem(k) || localStorage.getItem(k) || ""; } catch (e) { return ""; } },
    set(k, v, keep) { try { sessionStorage.setItem(k, v); if (keep) localStorage.setItem(k, v); else localStorage.removeItem(k); } catch (e) {} },
    del(k) { try { sessionStorage.removeItem(k); localStorage.removeItem(k); } catch (e) {} },
  };
  async function gh(path, opt = {}) {
    const r = await fetch(API + path, { ...opt, headers: { Accept: "application/vnd.github+json", Authorization: "Bearer " + token, "X-GitHub-Api-Version": "2022-11-28", ...(opt.body ? { "Content-Type": "application/json" } : {}) } });
    if (!r.ok) { let m = ""; try { m = (await r.json()).message; } catch (e) {} throw new Error(`${r.status} ${m || r.statusText}`); }
    const t = r.status === 204 ? "" : await r.text();
    return t ? JSON.parse(t) : null;
  }
  const b64u = s => btoa(String.fromCharCode(...new TextEncoder().encode(s)));
  const u64 = b => new TextDecoder().decode(Uint8Array.from(atob(b.replace(/\n/g, "")), c => c.charCodeAt(0)));
  const when = iso => iso ? iso.replace("T", " ").slice(0, 16) : "–";
  const guessRepo = () => location.hostname.endsWith("github.io") ? `${location.hostname.split(".")[0]}/${location.pathname.split("/").filter(Boolean)[0] || ""}` : "";
  const connected = () => !!info;

  async function loadPublic() {
    try { const r = await fetch("data/status.json", { cache: "no-cache" }); status = r.ok ? await r.json() : {}; } catch (e) { status = {}; }
    if (!cfg) { try { const r = await fetch("config/sources.json", { cache: "no-cache" }); cfg = r.ok ? await r.json() : null; } catch (e) {} }
  }
  async function connect() {
    repo = $("adRepo").value.trim().replace(/^https:\/\/github\.com\//, "").replace(/\/$/, "");
    token = $("adToken").value.trim();
    if (!/^[\w.-]+\/[\w.-]+$/.test(repo) || !token) return toast("저장소와 토큰을 넣어 주세요");
    $("adConn").textContent = "연결하는 중…";
    try {
      info = await gh(`/repos/${repo}`);
      store.set(TK, token, $("adRemember").checked); store.set(RP, repo, true);
      try { const f = await gh(`/repos/${repo}/contents/config/sources.json`); cfg = JSON.parse(u64(f.content)); cfgSha = f.sha; } catch (e) { cfgSha = null; }
      try { const f = await gh(`/repos/${repo}/contents/data/status.json`); status = JSON.parse(u64(f.content)); } catch (e) {}
      await loadSecrets(); await loadRuns();
    } catch (e) { info = null; $("adConn").textContent = `연결 실패: ${e.message}`; return; }
    render();
  }
  async function loadSecrets() {
    try { const j = await gh(`/repos/${repo}/actions/secrets?per_page=100`); secretsSet = Object.fromEntries(j.secrets.map(s => [s.name, s.updated_at])); }
    catch (e) { secretsSet = null; toast("인증키 목록을 못 읽었습니다: " + e.message); }
  }
  async function loadRuns() {
    if (!connected()) return;
    try {
      const j = await gh(`/repos/${repo}/actions/runs?per_page=6`);
      $("adRuns").innerHTML = j.workflow_runs.map(r => {
        const st = r.status !== "completed" ? ["", "진행 중"] : r.conclusion === "success" ? ["ok", "성공"] : ["err", "실패"];
        return `<a class="run" href="${esc(r.html_url)}" target="_blank" rel="noopener"><span><i class="dot ${st[0]}"></i>${st[1]}</span><span>${esc(r.name)} <span class="eyebrow">${esc(r.event === "schedule" ? "자동" : "수동")}</span></span><span class="eyebrow">${esc(when(new Date(r.created_at).toLocaleString("sv-SE")))}</span></a>`;
      }).join("") || '<p class="eyebrow">아직 실행 기록이 없습니다</p>';
    } catch (e) { $("adRuns").innerHTML = `<p class="eyebrow">실행 기록을 못 읽었습니다: ${esc(e.message)}</p>`; }
  }
  async function saveSecret(name, value) {
    if (!window.nacl) await new Promise((ok, no) => { const s = document.createElement("script"); s.src = "assets/vendor/nacl-fast.min.js"; s.onload = ok; s.onerror = no; document.head.append(s); });
    if (!window.sealForGitHub) await new Promise((ok, no) => { const s = document.createElement("script"); s.src = "assets/sealbox.js"; s.onload = ok; s.onerror = no; document.head.append(s); });
    const pk = await gh(`/repos/${repo}/actions/secrets/public-key`);
    await gh(`/repos/${repo}/actions/secrets/${name}`, { method: "PUT", body: JSON.stringify({ encrypted_value: window.sealForGitHub(value, pk.key), key_id: pk.key_id }) });
  }
  async function saveConfig() {
    readForm();
    const body = { message: "관리자 화면에서 수집 설정 변경", content: b64u(JSON.stringify(cfg, null, 2) + "\n"), ...(cfgSha ? { sha: cfgSha } : {}) };
    const r = await gh(`/repos/${repo}/contents/config/sources.json`, { method: "PUT", body: JSON.stringify(body) });
    cfgSha = r.content.sha; dirty = false; $("adCfgMsg").textContent = "저장했습니다. 다음 수집부터 적용됩니다.";
  }
  async function dispatch(inputs) {
    await gh(`/repos/${repo}/actions/workflows/price.yml/dispatches`, { method: "POST", body: JSON.stringify({ ref: info.default_branch, inputs }) });
    toast("수집을 시작했습니다. 몇 분 뒤 기록에 보입니다"); setTimeout(loadRuns, 4000);
  }
  const b64url = u => btoa(String.fromCharCode(...u)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  function parsePush(code) {
    const m = /^KREIPUSH1\.([\w-]+)$/.exec((code || "").replace(/\s+/g, ""));
    if (!m) throw new Error("알림 코드 모양이 아닙니다");
    const t = m[1].replace(/-/g, "+").replace(/_/g, "/");
    const j = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(t + "===".slice((t.length + 3) % 4)), c => c.charCodeAt(0))));
    if (!/^https:\/\//.test(j?.s?.endpoint || "") || !j.s.keys?.p256dh || !j.s.keys?.auth) throw new Error("알림 코드가 깨졌습니다");
    const times = Array.isArray(j.times) ? j.times.map(Number).filter(h => h === 7 || h === 14) : [7];
    const f = j.fields || {}, fields = { py: f.py !== false, pn: f.pn !== false, vol: !!f.vol };
    return { s: j.s, items: Array.isArray(j.items) ? j.items.map(String).slice(0, 12) : [], name: String(j.name || "휴대폰").slice(0, 20), times, fields };
  }
  const SLOTS = 8;
  async function devId(endpoint) {
    const h = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(endpoint)));
    return [...h.slice(0, 5)].map(x => x.toString(16).padStart(2, "0")).join("");
  }
  async function removePush(code) {
    const id = await devId(parsePush(code).s.endpoint), d = (cfg?.push?.devices || []).find(x => x.id === id);
    if (!d) return true;
    try { await gh(`/repos/${repo}/actions/secrets/PUSH_SUB_${d.slot}`, { method: "DELETE" }); } catch (err) { if (!/^404/.test(err.message)) throw err; }
    cfg.push.devices = cfg.push.devices.filter(x => x !== d); await saveConfig(); await loadSecrets(); render();
    return true;
  }
  async function addPush(code) {
    const p = parsePush(code);
    const id = await devId(p.s.endpoint);
    cfg ??= {}; cfg.push ??= {}; const devs = cfg.push.devices ??= [];
    let d = devs.find(x => x.id === id);
    if (!d) {
      const used = new Set(devs.map(x => x.slot)), slot = [...Array(SLOTS)].map((_, i) => i + 1).find(i => !used.has(i));
      if (!slot) throw new Error(`휴대폰은 ${SLOTS}대까지입니다. 안 쓰는 기기를 지워 주세요`);
      d = { slot, id }; devs.push(d);
    }
    Object.assign(d, { name: p.name, items: p.items, times: p.times, fields: p.fields, added: new Date().toISOString().slice(0, 10) });
    await saveSecret(`PUSH_SUB_${d.slot}`, JSON.stringify(p));
    await saveConfig(); await loadSecrets(); render();
    return `${p.name} · ${d.slot}번 칸`;
  }
  async function pushReady() {
    if (cfg?.push?.vapid_public && secretsSet?.VAPID_PRIVATE_KEY) return toast("이미 준비돼 있습니다");
    const kp = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign"]);
    const der = new Uint8Array(await crypto.subtle.exportKey("pkcs8", kp.privateKey));
    const raw = new Uint8Array(await crypto.subtle.exportKey("raw", kp.publicKey));
    await saveSecret("VAPID_PRIVATE_KEY", b64url(der));
    cfg ??= {}; (cfg.push ??= {}).vapid_public = b64url(raw);
    await saveConfig(); await loadSecrets(); render();
    toast("알림 준비가 끝났습니다. 이제 휴대폰에서 '알림 받기'를 누르세요");
  }
  function renderPush() {
    const on = connected();
    const devs = cfg?.push?.devices || [];
    const ready = !!(cfg?.push?.vapid_public && secretsSet?.VAPID_PRIVATE_KEY);
    const st = status.push || {};
    $("adPush").innerHTML = !on ? '<p class="eyebrow">연결하면 보입니다</p>' :
      `<p class="eyebrow" style="margin:0 0 6px"><i class="dot ${ready ? "ok" : ""}"></i>${ready ? "알림 준비됨" : "알림 준비 전"}${st.last_run ? ` · 마지막 발송 ${esc(when(st.last_run))} · ${esc(st.message || "")}` : ""}</p>` +
      (devs.length ? devs.map(d => `<div class="sec"><div class="h"><span><b>${esc(d.name || "휴대폰")}</b> <span class="eyebrow">${d.slot}번 칸 · ${esc((d.times || [7]).map(t => t + "시").join("·") || "시간 꺼짐")} · ${esc((d.items || []).join(", ") || "6개 품목 전체")}</span></span><span class="eyebrow">${esc(d.added || "")} <button class="btn" type="button" data-pdel="${d.slot}">삭제</button></span></div></div>`).join("")
        : '<p class="eyebrow">알림 받는 휴대폰이 아직 없습니다</p>');
    $("adPushReady").disabled = !on || ready; $("adPushAdd").disabled = !on || !ready; $("adPushTest").disabled = !on || !ready || !devs.length;
  }
  /* 앱 배포 (GitHub Releases) */
  let APPS = null;
  async function loadApps() {
    if (!APPS) { try { APPS = (await (await fetch("config/apps.json", { cache: "no-cache" })).json()).apps; } catch (e) { APPS = []; } }
    $("arApp").innerHTML = APPS.map(a => `<option value="${esc(a.id)}">${esc(a.name)} (${esc(a.platform)})</option>`).join("");
    if (!connected()) { $("arList").innerHTML = ""; return; }
    try {
      const rel = await gh(`/repos/${repo}/releases?per_page=20`);
      $("arList").innerHTML = rel.length ? rel.map(r => `<div class="sec"><div class="h"><span><b>${esc(r.name || r.tag_name)}</b>${r.prerelease ? " <span class=\"eyebrow\">시험판</span>" : ""}</span><span class="eyebrow">${esc((r.published_at || "").slice(0, 10))} · 파일 ${r.assets.length}개 · <a href="${esc(r.html_url)}" target="_blank" rel="noopener">GitHub에서 보기</a></span></div></div>`).join("") : '<p class="eyebrow">아직 올린 버전이 없습니다</p>';
    } catch (e) { $("arList").innerHTML = `<p class="eyebrow">버전 목록을 못 읽었습니다: ${esc(e.message)}</p>`; }
  }
  async function release() {
    const a = APPS.find(x => x.id === $("arApp").value), ver = $("arVer").value.trim().replace(/^v/i, ""), file = $("arFile").files[0];
    if (!a || !/^[\w.-]+$/.test(ver)) return toast("버전을 1.0.0 처럼 넣어 주세요");
    if (!file) return toast("올릴 파일을 골라 주세요");
    const tag = a.tag_prefix + ver, msg = t => $("arMsg").textContent = t;
    msg("버전 만드는 중…");
    const r = await gh(`/repos/${repo}/releases`, { method: "POST", body: JSON.stringify({ tag_name: tag, target_commitish: info.default_branch, name: `${a.name} ${ver}`, body: $("arNotes").value.trim(), prerelease: $("arPre").checked }) });
    msg(`파일 올리는 중… (${(file.size / 1e6).toFixed(1)}MB)`);
    const safe = `${a.id}-${ver}${(file.name.match(/\.[a-z0-9]+$/i) || [".apk"])[0]}`;
    try {
      const u = await fetch(`https://uploads.github.com/repos/${repo}/releases/${r.id}/assets?name=${encodeURIComponent(safe)}`, { method: "POST", headers: { Authorization: "Bearer " + token, Accept: "application/vnd.github+json", "Content-Type": file.type || "application/octet-stream" }, body: file });
      if (!u.ok) throw new Error(u.status + " " + ((await u.json().catch(() => ({}))).message || ""));
      msg(""); toast(`${a.name} ${ver} 올렸습니다`); $("arVer").value = ""; $("arNotes").value = ""; $("arFile").value = "";
    } catch (e) {
      msg(""); $("arMsg").innerHTML = `버전은 만들었지만 파일 올리기가 막혔습니다(${esc(e.message)}). <a href="${esc(r.html_url.replace("/tag/", "/edit/"))}" target="_blank" rel="noopener">GitHub 편집 화면</a>에서 파일을 끌어다 놓고 Update를 눌러 주세요.`;
    }
    loadApps();
  }
  function readForm() {
    if (!cfg) return;
    document.querySelectorAll("#adSources input[data-src]").forEach(i => { (cfg[i.dataset.src] ??= {}).enabled = i.checked; });
    cfg.news ??= {}; cfg.news.keywords ??= {};
    document.querySelectorAll("#adKw input").forEach(i => { cfg.news.keywords[i.dataset.f] = i.value.split(",").map(s => s.trim()).filter(Boolean).slice(0, 5); });
    const k = +$("adKeep").value, r = +$("adRecent").value;
    if (k) cfg.news.keep_days = Math.min(90, Math.max(3, k));
    if (r) (cfg.price ??= {}).recent_days = Math.min(60, Math.max(3, r));
  }

  function render() {
    const on = connected(), ro = !on;
    $("adConn").innerHTML = on ? `<span class="state ok"><i></i>${esc(repo)} 연결됨${info.permissions?.admin || info.permissions?.push ? "" : " · 쓰기 권한 없음"}</span>` :
      isSample() && !location.hostname.endsWith("github.io") ? "미리보기에서는 GitHub에 연결할 수 없습니다. 앱 주소(github.io)에서 열어 주세요." : "연결 안 됨 · 상태 보기만 가능합니다";
    $("adSources").innerHTML = SOURCES.map(s => {
      const st = status[s.id] || {}, en = s.soon ? !!cfg?.[s.id]?.enabled : cfg?.[s.id]?.enabled !== false;
      const dot = !en ? "off" : !st.last_run ? "" : st.ok ? "ok" : "err";
      const msg = !en ? "꺼져 있음" : !st.last_run ? (isSample() ? "아직 연결 전 · 예시 데이터로 보는 중" : "아직 실행 기록 없음") : `${st.ok ? "정상" : "오류"} · 마지막 실행 ${when(st.last_run)}${st.last_ok && !st.ok ? ` · 마지막 성공 ${when(st.last_ok)}` : ""} · ${st.message || ""}${st.data_end ? ` · 자료 ${st.data_end}까지` : ""}`;
      return `<div class="src"><span><b><i class="dot ${dot}"></i>${esc(s.name)}</b><div class="eyebrow">${esc(s.sub)}</div></span>
        <label class="sw" title="켜기·끄기"><input type="checkbox" data-src="${s.id}" aria-label="${esc(s.name)} 켜기"${en ? " checked" : ""}${ro || s.soon ? " disabled" : ""}><span></span></label>
        <div class="msg">${esc(msg)}</div></div>`;
    }).join("");
    $("adSaveCfg").disabled = ro;
    $("adSecrets").innerHTML = Object.entries(SECRETS).map(([name, [label, url]]) => {
      const set = secretsSet && secretsSet[name];
      return `<div class="sec"><div class="h"><span><b>${esc(label)}</b> <code>${name}</code></span><span class="eyebrow">${!on ? "–" : secretsSet == null ? "확인 불가" : set ? `저장됨 · ${esc(when(set))}` : "없음"}</span></div>
        <div class="row2"><input type="password" autocomplete="new-password" data-sec="${name}" placeholder="${set ? "새 값으로 바꾸기" : "값 붙여넣기"}"${ro ? " disabled" : ""} aria-label="${esc(label)}">
        <button class="btn primary" type="button" data-save="${name}"${ro ? " disabled" : ""}>저장</button><button class="btn" type="button" data-del="${name}"${ro || !set ? " disabled" : ""}>삭제</button></div>
        <div class="eyebrow" style="margin-top:4px"><a href="${url}" target="_blank" rel="noopener">발급받는 곳 ›</a></div></div>`;
    }).join("");
    document.querySelectorAll("[data-run]").forEach(b => b.disabled = ro);
    $("adBackfillGo").disabled = ro; $("adBackfill").value ||= cfg?.price?.backfill_from || "2020-01-01";
    const kw = cfg?.news?.keywords || {};
    $("adKw").innerHTML = FRUITS.map(([id, name]) => `<label class="kw"><span><img src="${IMG(id)}" alt="" style="width:22px;height:22px;vertical-align:middle;margin-right:4px">${name}</span><input data-f="${id}" value="${esc((kw[id] || []).join(", "))}"${ro ? " disabled" : ""} aria-label="${name} 뉴스 검색어"></label>`).join("");
    $("adKeep").value = cfg?.news?.keep_days || 30; $("adRecent").value = cfg?.price?.recent_days || 14;
    $("adKeep").disabled = $("adRecent").disabled = ro;
    renderPush();
    $("arGo").disabled = ro; loadApps();
  }

  /* 이벤트 */
  $("adConnect").onclick = connect;
  $("adLogout").onclick = () => { store.del(TK); token = ""; info = null; secretsSet = null; $("adToken").value = ""; $("adRuns").innerHTML = '<p class="eyebrow">연결하면 보입니다</p>'; render(); toast("연결을 끊고 이 기기의 토큰을 지웠습니다"); };
  $("v-admin").addEventListener("change", e => { if (e.target.matches("[data-src], #adKw input, #adKeep, #adRecent")) { dirty = true; $("adCfgMsg").textContent = "저장하지 않은 변경이 있습니다"; } });
  $("adSaveCfg").onclick = async () => { try { await saveConfig(); toast("설정을 저장했습니다"); } catch (e) { toast("저장 실패: " + e.message); } };
  $("adSecrets").onclick = async e => {
    const s = e.target.closest("[data-save]"), d = e.target.closest("[data-del]");
    if (s) {
      const inp = document.querySelector(`[data-sec="${s.dataset.save}"]`), v = inp.value.trim();
      if (!v) return toast("값을 넣어 주세요");
      s.disabled = true;
      try { await saveSecret(s.dataset.save, v); inp.value = ""; await loadSecrets(); render(); toast(`${s.dataset.save} 저장했습니다`); }
      catch (err) { toast("저장 실패: " + err.message); s.disabled = false; }
    } else if (d) {
      if (d.dataset.confirm !== "1") { d.dataset.confirm = "1"; d.textContent = "정말 삭제"; setTimeout(() => { d.dataset.confirm = ""; d.textContent = "삭제"; }, 4000); return; }
      try { await gh(`/repos/${repo}/actions/secrets/${d.dataset.del}`, { method: "DELETE" }); await loadSecrets(); render(); toast("삭제했습니다"); }
      catch (err) { toast("삭제 실패: " + err.message); }
    }
  };
  document.querySelectorAll("[data-run]").forEach(b => b.onclick = async () => { try { await dispatch({ only: b.dataset.run, backfill: "" }); } catch (e) { toast("실행 실패: " + e.message); } });
  $("adBackfillGo").onclick = async () => { const d = $("adBackfill").value; if (!d) return toast("시작일을 골라 주세요"); try { await dispatch({ only: "price", backfill: d }); } catch (e) { toast("실행 실패: " + e.message); } };
  $("adPushReady").onclick = async e => { e.target.disabled = true; try { await pushReady(); } catch (err) { toast("준비 실패: " + err.message); e.target.disabled = false; } };
  $("adPushAdd").onclick = async () => { try { const n = await addPush($("adPushCode").value); $("adPushCode").value = ""; toast(`휴대폰을 등록했습니다 (${n})`); } catch (err) { toast("등록 실패: " + err.message); } };
  $("adPushTest").onclick = async () => { try { await dispatch({ only: "push", backfill: "" }); toast("알림을 보내는 중입니다. 1~2분 뒤 휴대폰을 보세요"); } catch (err) { toast("실패: " + err.message); } };
  $("adPush").onclick = async e => {
    const d = e.target.closest("[data-pdel]"); if (!d) return;
    if (d.dataset.confirm !== "1") { d.dataset.confirm = "1"; d.textContent = "정말 삭제"; setTimeout(() => { d.dataset.confirm = ""; d.textContent = "삭제"; }, 4000); return; }
    const slot = +d.dataset.pdel;
    try {
      try { await gh(`/repos/${repo}/actions/secrets/PUSH_SUB_${slot}`, { method: "DELETE" }); } catch (err) { if (!/^404/.test(err.message)) throw err; }
      cfg.push.devices = (cfg.push.devices || []).filter(x => x.slot !== slot); await saveConfig(); await loadSecrets(); render(); toast("삭제했습니다");
    } catch (err) { toast("삭제 실패: " + err.message); }
  };
  $("arGo").onclick = async e => { e.target.disabled = true; try { await release(); } catch (err) { $("arMsg").textContent = ""; toast("올리기 실패: " + err.message); } e.target.disabled = false; };
  addEventListener("beforeunload", e => { if (dirty) { e.preventDefault(); } });

  window.FDAdmin = {
    // 정보 화면의 '알림 받기'에서 부릅니다. 이 기기에 관리자 토큰이 있으면 바로 등록하고 true.
    async removePush(code) { if (!(await ensure())) return false; return removePush(code); },
    async addPush(code) { if (!(await ensure())) return false; await addPush(code); return true; },
  };
  async function ensure() {
      if (!connected()) {
        const t = store.get(TK), r = store.get(RP) || guessRepo();
        if (!t || !r) return false;
        token = t; repo = r;
        try { info = await gh(`/repos/${repo}`); const f = await gh(`/repos/${repo}/contents/config/sources.json`); cfg = JSON.parse(u64(f.content)); cfgSha = f.sha; await loadSecrets(); } catch (e) { info = null; return false; }
      }
      return true;
  }
  Object.assign(window.FDAdmin, {
    async show() {
      if (!$("adRepo").value) $("adRepo").value = store.get(RP) || guessRepo();
      const t = store.get(TK); if (t && !$("adToken").value) { $("adToken").value = t; $("adRemember").checked = (() => { try { return !!localStorage.getItem(TK); } catch (e) { return false; } })(); }
      await loadPublic(); render();
      if (t && !connected() && $("adRepo").value) connect();
    },
  });
}
