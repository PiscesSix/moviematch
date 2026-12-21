// MovieMatch UI: chế độ khách (xem sau lưu localStorage), đăng nhập chung tùy chọn (Hub Auth), gợi ý tìm kiếm, carousel.
(() => {
  const TOKEN = "hub_token", LOCAL = "mm_watchlist";
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const frag = new URLSearchParams(location.hash.slice(1));
  if (frag.get("hub_token")) { localStorage.setItem(TOKEN, frag.get("hub_token")); history.replaceState(null, "", location.pathname + location.search); }
  const parse = t => { try { return JSON.parse(atob(t.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))); } catch { return null; } };
  let tok = localStorage.getItem(TOKEN), claims = tok && parse(tok);
  if (claims && claims.exp * 1000 < Date.now()) { localStorage.removeItem(TOKEN); tok = claims = null; }

  const toast = msg => { const t = $("#toast"); if (!t) return; t.textContent = msg; t.classList.add("show"); clearTimeout(toast.h); toast.h = setTimeout(() => t.classList.remove("show"), 2200); };
  const api = (method, path) => fetch(path, { method, headers: tok ? { Authorization: `Bearer ${tok}` } : {} });
  const localGet = () => { try { return JSON.parse(localStorage.getItem(LOCAL)) || []; } catch { return []; } };
  const localSet = a => localStorage.setItem(LOCAL, JSON.stringify([...new Set(a)].slice(0, 100)));
  const loginUrl = () => `${$("#who")?.dataset.auth}/dang-nhap?return=${encodeURIComponent(location.origin + location.pathname)}`;

  // ---- trạng thái danh sách (khách: localStorage; đã đăng nhập: server) ----
  let saved = new Set();
  const paint = () => {
    $$("button.wl").forEach(b => {
      const on = saved.has(+b.dataset.movie);
      b.setAttribute("aria-pressed", on); b.classList.toggle("saved", on);
      const lab = $("span", b); if (lab) lab.textContent = on ? "Đã lưu" : "Xem sau";
      b.title = on ? "Bỏ khỏi danh sách xem sau" : "Xem sau";
    });
    const c = $("#wlCount"); if (c) { c.textContent = saved.size; c.hidden = !saved.size; }
  };
  async function load() {
    if (claims) {
      // gộp danh sách khách vào tài khoản ngay lần đăng nhập đầu
      for (const id of localGet()) await api("PUT", `/api/watchlist/${id}`).catch(() => {});
      localSet([]);
      const r = await api("GET", "/api/watchlist");
      if (r.status === 401) { localStorage.removeItem(TOKEN); tok = claims = null; return load(); }
      saved = new Set((await r.json()).items.map(m => m.movie_id));
    } else saved = new Set(localGet());
    paint();
  }
  async function toggle(id) {
    const had = saved.has(id);
    if (had) saved.delete(id); else saved.add(id);
    paint();
    if (claims) {
      const r = await api(had ? "DELETE" : "PUT", `/api/watchlist/${id}`);
      if (r.status === 401) { localStorage.removeItem(TOKEN); location.reload(); return; }
    } else localSet([...saved]);
    toast(had ? "Đã bỏ khỏi danh sách xem sau" : "Đã lưu vào danh sách xem sau");
    if (had && $("#wlGrid")) renderWatchlist();
  }
  document.addEventListener("click", e => {
    const b = e.target.closest("button.wl");
    if (b) { e.preventDefault(); toggle(+b.dataset.movie); }
  });

  // ---- khu vực người dùng ----
  const who = $("#who");
  if (who && claims) {
    who.innerHTML = "";
    const n = document.createElement("span"); n.className = "user-chip"; n.textContent = claims.name || claims.username || "Tài khoản";
    const o = document.createElement("button"); o.type = "button"; o.className = "btn-login ghost"; o.textContent = "Đăng xuất";
    o.onclick = () => { localStorage.removeItem(TOKEN); location.reload(); };
    who.append(n, o);
  } else if (who) { const a = $(".btn-login", who); if (a) a.href = loginUrl(); }

  // ---- trang xem sau ----
  async function renderWatchlist() {
    const grid = $("#wlGrid"); if (!grid) return;
    const ids = [...saved].reverse();
    $("#guestNote").hidden = !!claims;
    $("#wlHint").textContent = ids.length ? `${ids.length} phim đã lưu${claims ? "" : " (chế độ khách)"}.` : "Danh sách đang trống.";
    $("#wlEmpty").hidden = !!ids.length; grid.innerHTML = "";
    if (!ids.length) return;
    const list = await (await fetch(`/api/movies/batch?ids=${ids.join(",")}`)).json();
    for (const m of list) {
      const c = document.createElement("div"); c.className = "card";
      const a = document.createElement("a"); a.className = "poster"; a.href = `/recommendations/${m.movie_id}`; a.title = m.name;
      const art = document.createElement("div"); art.className = "art" + (m.poster_url ? " has-img" : ""); art.setAttribute("style", m.style);
      if (m.poster_url) { const i = new Image(); i.src = m.poster_url; i.alt = `Poster ${m.name}`; i.loading = "lazy"; i.onerror = () => { art.classList.remove("has-img"); i.remove(); }; art.append(i); }
      for (const [tag, cls, txt] of [["span", "g", m.genre_vi], ["strong", "", m.name], ["em", "", m.year || ""]]) { const x = document.createElement(tag); if (cls) x.className = cls; x.textContent = txt; art.append(x); }
      const r = document.createElement("span"); r.className = "tag r"; r.textContent = `★ ${m.average_rating.toFixed(1)}`;
      a.append(art, r);
      const b = document.createElement("button"); b.type = "button"; b.className = "wl icon saved"; b.dataset.movie = m.movie_id; b.setAttribute("aria-pressed", "true"); b.setAttribute("aria-label", `Bỏ ${m.name}`);
      b.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12v18l-6-4-6 4z"/></svg>';
      const meta = document.createElement("div"); meta.className = "meta"; const h = document.createElement("h3"), p = document.createElement("p");
      const l = document.createElement("a"); l.href = a.href; l.textContent = m.name; h.append(l); p.textContent = [m.year, m.genre_vi].filter(Boolean).join(" · "); meta.append(h, p);
      c.append(a, b, meta); grid.append(c);
    }
  }
  load().then(renderWatchlist);

  // ---- sắp xếp danh sách gợi ý ----
  const ss = $("#simSort"), sg = $("#simGrid");
  if (ss && sg) ss.addEventListener("change", () => {
    const k = ss.value, cards = [...sg.children];
    cards.sort((a, b) => k === "sim" ? b.dataset.sim - a.dataset.sim : +b.dataset[k] - +a.dataset[k] || b.dataset.sim - a.dataset.sim);
    cards.forEach(c => sg.append(c));
  });

  // ---- gợi ý tìm kiếm ----
  const q = $("#q"), sug = $("#sug"); let timer, ctl, idx = -1;
  const close = () => { sug.hidden = true; q.setAttribute("aria-expanded", "false"); idx = -1; };
  if (q) {
    q.addEventListener("input", () => {
      clearTimeout(timer); const v = q.value.trim(); if (v.length < 2) return close();
      timer = setTimeout(async () => {
        ctl?.abort(); ctl = new AbortController();
        try {
          const d = await (await fetch(`/api/suggest?q=${encodeURIComponent(v)}`, { signal: ctl.signal })).json();
          sug.innerHTML = "";
          if (!d.length) { const li = document.createElement("li"); li.className = "none"; li.textContent = "Không có phim phù hợp"; sug.append(li); }
          d.forEach(m => { const li = document.createElement("li"); li.setAttribute("role", "option"); const a = document.createElement("a"); a.href = `/recommendations/${m.movie_id}`;
            const s = document.createElement("span"); s.textContent = m.name; const y = document.createElement("small"); y.textContent = [m.year, "★ " + m.average_rating.toFixed(1)].filter(Boolean).join(" · "); a.append(s, y); li.append(a); sug.append(li); });
          sug.hidden = false; q.setAttribute("aria-expanded", "true"); idx = -1;
        } catch {}
      }, 180);
    });
    q.addEventListener("keydown", e => {
      const items = $$("a", sug);
      if (e.key === "Escape") close();
      else if ((e.key === "ArrowDown" || e.key === "ArrowUp") && items.length) { e.preventDefault(); idx = (idx + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length; items.forEach((a, i) => a.classList.toggle("act", i === idx)); }
      else if (e.key === "Enter" && idx >= 0) { e.preventDefault(); items[idx].click(); }
    });
    document.addEventListener("click", e => { if (!e.target.closest(".top-search")) close(); });
  }

  // ---- carousel trang chủ ----
  const hero = $(".hero");
  if (hero) {
    const slides = $$(".slide", hero), dots = $$(".dot", hero); let i = 0, t;
    const go = n => { i = (n + slides.length) % slides.length; slides.forEach((s, k) => { s.classList.toggle("on", k === i); s.setAttribute("aria-hidden", k !== i); }); dots.forEach((d, k) => d.classList.toggle("on", k === i)); };
    const play = () => { clearInterval(t); if (!matchMedia("(prefers-reduced-motion: reduce)").matches) t = setInterval(() => go(i + 1), 7000); };
    $("#hPrev").onclick = () => { go(i - 1); play(); }; $("#hNext").onclick = () => { go(i + 1); play(); };
    dots.forEach(d => d.onclick = () => { go(+d.dataset.go); play(); });
    hero.addEventListener("mouseenter", () => clearInterval(t)); hero.addEventListener("mouseleave", play);
    hero.addEventListener("focusin", () => clearInterval(t)); hero.addEventListener("focusout", play);
    let x0 = null; hero.addEventListener("touchstart", e => x0 = e.touches[0].clientX, { passive: true });
    hero.addEventListener("touchend", e => { if (x0 !== null) { const d = e.changedTouches[0].clientX - x0; if (Math.abs(d) > 50) { go(i + (d < 0 ? 1 : -1)); play(); } x0 = null; } });
    play();
  }

  // ---- thanh thể loại: mũi tên, mờ hai đầu, tự cuộn tới mục đang chọn ----
  $$(".chipscroll").forEach(w => {
    const r = $(".chiprow", w), p = $(".prev", w), n = $(".next", w);
    const upd = () => { const s = r.scrollLeft < 6, e = r.scrollLeft + r.clientWidth > r.scrollWidth - 6; w.classList.toggle("at-start", s); w.classList.toggle("at-end", e); p.hidden = s; n.hidden = e; };
    p.onclick = () => r.scrollBy({ left: -r.clientWidth * .7 }); n.onclick = () => r.scrollBy({ left: r.clientWidth * .7 });
    r.addEventListener("scroll", upd, { passive: true }); addEventListener("resize", upd);
    const on = $(".gchip.on", r); if (on) r.scrollLeft = on.offsetLeft - r.clientWidth / 2 + on.offsetWidth / 2;
    upd();
  });

  // ---- mũi tên cuộn hàng phim ----
  $$(".strip-wrap").forEach(w => {
    const s = $(".strip", w), p = $(".prev", w), n = $(".next", w);
    const upd = () => { p.hidden = s.scrollLeft < 8; n.hidden = s.scrollLeft + s.clientWidth > s.scrollWidth - 8; };
    p.onclick = () => s.scrollBy({ left: -s.clientWidth * .85, behavior: "smooth" }); n.onclick = () => s.scrollBy({ left: s.clientWidth * .85, behavior: "smooth" });
    s.addEventListener("scroll", upd, { passive: true }); addEventListener("resize", upd); upd();
  });
})();
