/* KREI FAIOS 공통 이동 메뉴. PC는 상단 #tabs, 휴대폰은 아래 탭 바(자동으로 붙음).
   시세 앱 안의 화면은 index.html#home 처럼 주소 끝(#)으로 구분합니다. */
{
  const I = {
    home: '<path d="M4 11.5 12 5l8 6.5V20a1 1 0 0 1-1 1h-4.5v-5.5h-5V21H5a1 1 0 0 1-1-1z"/>',
    volume: '<path d="M4 20h16M7 20v-6M12 20V8M17 20v-9"/><path d="M5 6l4 2 4-3 6 2"/>',
    compare: '<path d="M5 20V10M12 20V4M19 20v-7"/>',
    data: '<path d="M12 4v11m0 0-4.5-4.5M12 15l4.5-4.5M5 20h14"/>',
    about: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.5M12 7.6v.1"/>',
    apps: '<rect x="7" y="3.5" width="10" height="17" rx="2.2"/><path d="M11 17.5h2"/>',
    weather: '<path d="M7.5 18.5h9.5a3.5 3.5 0 0 0 .4-7A5.5 5.5 0 0 0 6.9 11 3.8 3.8 0 0 0 7.5 18.5z"/>',
  };
  const TABS = [
    { id: "home", href: "index.html#home", label: "시세" },
    { id: "volume", href: "index.html#volume", label: "거래량" },
    { id: "compare", href: "index.html#compare", label: "비교" },
    { id: "data", href: "index.html#data", label: "자료" },
    { id: "about", href: "index.html#about", label: "정보" },
    { id: "apps", href: "apps.html", label: "앱" },
    { id: "weather", href: "weather.html", label: "기상" },
  ];
  const page = /weather\.html$/.test(location.pathname) ? "weather" : /apps\.html$/.test(location.pathname) ? "apps" : "index";
  const onIndex = page === "index";
  const current = () => {
    if (!onIndex) return page;
    const h = location.hash.slice(1);
    if (!h || h === "home" || h.startsWith("fruit-")) return "home";
    if (h === "admin") return "about";
    return TABS.some(t => t.id === h) ? h : "home";
  };
  const link = (t, icon) => {
    const href = onIndex && t.id !== "weather" && t.id !== "apps" ? "#" + t.id : t.href;
    const ic = icon ? `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${I[t.id]}</svg>` : "";
    return `<a href="${href}" data-tab="${t.id}">${ic}<span>${t.label}</span></a>`;
  };
  const top = document.getElementById("tabs");
  if (top) { top.setAttribute("aria-label", "화면"); top.innerHTML = TABS.map(t => link(t, false)).join(""); }
  let bottom = document.getElementById("bottombar");
  if (!bottom) { bottom = document.createElement("nav"); bottom.id = "bottombar"; document.body.append(bottom); }
  bottom.setAttribute("aria-label", "화면");
  bottom.innerHTML = TABS.map(t => link(t, true)).join("");
  const mark = () => {
    const c = current();
    document.querySelectorAll("#tabs a, #bottombar a").forEach(a => {
      if (a.dataset.tab === c) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
  };
  mark();
  addEventListener("hashchange", mark);
  if ("serviceWorker" in navigator && location.protocol === "https:" && location.hostname.endsWith("github.io")) {
    navigator.serviceWorker.register("sw.js").catch(() => {});
  }
}
