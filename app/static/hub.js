// Đăng nhập chung: nhan token tu dich vu Hub Auth (fragment #hub_token=...), goi API kem Bearer.
(() => {
  const KEY = "hub_token";
  const frag = new URLSearchParams(location.hash.slice(1));
  if (frag.get("hub_token")) {
    localStorage.setItem(KEY, frag.get("hub_token"));
    history.replaceState(null, "", location.pathname + location.search); // khong de token lai tren URL
  }
  const parse = t => { try { return JSON.parse(atob(t.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))); } catch { return null; } };
  let tok = localStorage.getItem(KEY), claims = tok && parse(tok);
  if (claims && claims.exp * 1000 < Date.now()) { localStorage.removeItem(KEY); tok = claims = null; }

  const who = document.getElementById("who");
  const portal = who && who.dataset.auth;  // dich vu dang nhap doc lap (Hub Auth)
  if (who) {
    if (claims) { who.innerHTML = ""; const s = document.createElement("span"); s.textContent = claims.name || claims.username; const b = document.createElement("button"); b.className = "linkbtn"; b.textContent = "Đăng xuất"; b.onclick = () => { localStorage.removeItem(KEY); location.reload(); }; who.append(s, b); }
    else if (portal) { const a = document.createElement("a"); a.href = `${portal}/dang-nhap?return=${encodeURIComponent(location.origin + location.pathname)}`; a.textContent = "Đăng nhập"; a.className = "docs-link"; who.append(a); }
  }
  const call = (method, path) => fetch(path, { method, headers: tok ? { Authorization: `Bearer ${tok}` } : {} });

  document.querySelectorAll("button.wl").forEach(btn => btn.addEventListener("click", async e => {
    e.preventDefault(); e.stopPropagation();
    if (!claims) { if (portal) location.href = `${portal}/dang-nhap?return=${encodeURIComponent(location.href.split("#")[0])}`; return; }
    const r = await call("PUT", `/api/watchlist/${btn.dataset.movie}`);
    if (r.status === 204) { btn.textContent = btn.classList.contains("wide") ? "Đã lưu" : "✓"; btn.disabled = true; }
    else if (r.status === 401) { localStorage.removeItem(KEY); location.reload(); }
  }));

  const grid = document.getElementById("wlGrid");
  if (grid) {
    const hint = document.getElementById("wlHint");
    if (!claims) { hint.textContent = "Bạn chưa đăng nhập. Hãy dùng nút Đăng nhập ở góc trên bên phải."; }
    else call("GET", "/api/watchlist").then(r => r.json()).then(d => {
      hint.textContent = d.count ? `${d.count} phim đã lưu.` : "Chưa có phim nào. Mở trang gợi ý của một phim và bấm “+ Xem sau” để lưu.";
      d.items.forEach(m => {
        const a = document.createElement("article"); a.className = "card";
        const h = document.createElement("h3"), p = document.createElement("p"), s = document.createElement("small"), x = document.createElement("button");
        const link = document.createElement("a"); link.href = `/recommendations/${m.movie_id}`; link.textContent = m.title; h.append(link);
        p.textContent = m.genres.replaceAll("|", " / "); s.textContent = `${m.average_rating.toFixed(2)}/5 / ${m.rating_count} lượt`;
        x.className = "wl"; x.textContent = "×"; x.title = "Bỏ khỏi danh sách"; x.onclick = async () => { await call("DELETE", `/api/watchlist/${m.movie_id}`); a.remove(); };
        a.append(x, h, p, s); grid.append(a);
      });
    });
  }
})();
