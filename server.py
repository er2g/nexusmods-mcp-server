#!/usr/bin/env python3
"""NexusMods MCP Server — GraphQL + DownloadPopUp scraper, API key yok."""

import json
import re
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import unquote

from bs4 import BeautifulSoup
from curl_cffi.requests import AsyncSession
from mcp.server.fastmcp import FastMCP

# ── Config ────────────────────────────────────────────────────────────────────

COOKIES_PATH = Path(__file__).parent / "cookies.json"
NEXUS_WEB    = "https://www.nexusmods.com"
GRAPHQL_URL  = "https://next.nexusmods.com/api/graphql"
IMPERSONATE  = "chrome136"

mcp = FastMCP("nexusmods")
_game_id_cache: dict[str, int] = {}

# ── HTTP + GraphQL ─────────────────────────────────────────────────────────────

def _load_cookies() -> dict[str, str]:
    data = json.loads(COOKIES_PATH.read_text(encoding="utf-8"))
    return {c["name"]: c["value"] for c in data if "nexusmods" in c.get("domain", "")}


@asynccontextmanager
async def _session(timeout: int = 30):
    async with AsyncSession(
        impersonate=IMPERSONATE,
        cookies=_load_cookies(),
        headers={
            "Referer": "https://next.nexusmods.com",
            "Accept-Language": "en-US,en;q=0.9",
        },
        timeout=timeout,
        allow_redirects=True,
    ) as s:
        yield s


async def _gql(s: AsyncSession, query: str) -> dict:
    r = await s.post(
        GRAPHQL_URL,
        json={"query": query},
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Origin": "https://next.nexusmods.com",
            "Referer": "https://next.nexusmods.com/",
        },
    )
    return r.json()


async def _resolve_game_id(s: AsyncSession, game: str) -> int | None:
    if game in _game_id_cache:
        return _game_id_cache[game]
    d = await _gql(s, f'{{ game(domainName: "{game}") {{ id }} }}')
    gid = (d.get("data") or {}).get("game") or {}
    if gid.get("id"):
        _game_id_cache[game] = int(gid["id"])
        return _game_id_cache[game]
    return None


_SORT_MAP = {
    "relevance":    "[{relevance:    {direction: DESC}}]",
    "downloads":    "[{downloads:    {direction: DESC}}]",
    "endorsements": "[{endorsements: {direction: DESC}}]",
    "updated":      "[{updatedAt:    {direction: DESC}}]",
    "latest":       "[{createdAt:    {direction: DESC}}]",
}

# ── CDN URL (DownloadPopUp) ────────────────────────────────────────────────────

async def _get_cdn_url(s: AsyncSession, game: str, mod_id: int, file_id: int) -> str | None:
    game_id = await _resolve_game_id(s, game)
    if not game_id:
        return None
    r = await s.get(
        f"{NEXUS_WEB}/Core/Libs/Common/Widgets/DownloadPopUp",
        params={"id": file_id, "game_id": game_id},
        headers={
            "Referer": f"{NEXUS_WEB}/{game}/mods/{mod_id}?tab=files",
            "X-Requested-With": "XMLHttpRequest",
        },
    )
    if r.status_code != 200:
        return None

    soup = BeautifulSoup(r.text, "html.parser")
    inp = soup.select_one("#dl_link")
    if inp:
        val = str(inp.get("value", ""))
        if val.startswith("http"):
            return val

    for pat in (
        r'id=["\']dl_link["\'][^>]*value=["\']([^"\']+)["\']',
        r'value=["\']([^"\']+)["\'][^>]*id=["\']dl_link["\']',
        r'(https://files\.nexus-cdn\.com/[^\'"<>\s]+)',
    ):
        m = re.search(pat, r.text)
        if m:
            url = m.group(1)
            if url.startswith("http"):
                return url
    return None

# ── TOOLS ─────────────────────────────────────────────────────────────────────

@mcp.tool()
async def search_mods(
    game: str,
    query: str,
    sort: str = "downloads",
    page: int = 1,
) -> list[dict]:
    """
    NexusMods'ta mod ara.

    Args:
        game:  Oyun domain adı — "skyrimspecialedition", "fallout4", "cyberpunk2077" vb.
        query: Arama sorgusu
        sort:  relevance | downloads | endorsements | latest | updated
        page:  Sayfa numarası (1-based, her sayfa 20 sonuç)
    """
    sort_gql = _SORT_MAP.get(sort, _SORT_MAP["downloads"])
    offset   = (page - 1) * 20

    gql_query = f"""
    {{
      mods(
        facets: {{gameDomainName: ["{game}"]}}
        filter: {{name: {{value: "{query}", op: WILDCARD}}}}
        sort: {sort_gql}
        count: 20
        offset: {offset}
      ) {{
        nodes {{
          modId name summary author version downloads endorsements
          thumbnailUrl status
        }}
      }}
    }}
    """
    async with _session() as s:
        d = await _gql(s, gql_query)
        nodes = (d.get("data") or {}).get("mods", {}).get("nodes") or []
        return [
            {
                "id":           n["modId"],
                "name":         n["name"],
                "summary":      n.get("summary", "")[:200],
                "author":       n.get("author") or "",
                "version":      n.get("version", ""),
                "downloads":    n.get("downloads", 0),
                "endorsements": n.get("endorsements", 0),
                "thumbnail":    n.get("thumbnailUrl") or "",
                "url":          f"{NEXUS_WEB}/{game}/mods/{n['modId']}",
            }
            for n in nodes
        ]


@mcp.tool()
async def list_mods(
    game: str,
    sort: str = "downloads",
    page: int = 1,
) -> list[dict]:
    """
    Bir oyunun modlarını gözat (arama sorgusu olmadan).

    Args:
        game: Oyun domain adı
        sort: downloads | endorsements | latest | updated | relevance
        page: Sayfa numarası
    """
    sort_gql = _SORT_MAP.get(sort, _SORT_MAP["downloads"])
    offset   = (page - 1) * 20

    gql_query = f"""
    {{
      mods(
        facets: {{gameDomainName: ["{game}"]}}
        sort: {sort_gql}
        count: 20
        offset: {offset}
      ) {{
        nodes {{
          modId name summary author version downloads endorsements thumbnailUrl
        }}
      }}
    }}
    """
    async with _session() as s:
        d = await _gql(s, gql_query)
        nodes = (d.get("data") or {}).get("mods", {}).get("nodes") or []
        return [
            {
                "id":           n["modId"],
                "name":         n["name"],
                "summary":      n.get("summary", "")[:200],
                "author":       n.get("author") or "",
                "version":      n.get("version", ""),
                "downloads":    n.get("downloads", 0),
                "endorsements": n.get("endorsements", 0),
                "url":          f"{NEXUS_WEB}/{game}/mods/{n['modId']}",
            }
            for n in nodes
        ]


@mcp.tool()
async def get_mod_details(game: str, mod_id: int) -> dict:
    """
    Bir modun tam detaylarını getir.

    Args:
        game:   Oyun domain adı
        mod_id: Mod ID numarası
    """
    async with _session() as s:
        game_id = await _resolve_game_id(s, game)
        if not game_id:
            return {"error": f"Oyun bulunamadı: {game}"}

        d = await _gql(s, f"""
        {{
          mod(modId: {mod_id}, gameId: {game_id}) {{
            modId name summary description author version
            downloads endorsements pictureUrl thumbnailUrl
            status category createdAt updatedAt
            uploader {{ name memberId }}
            game {{ id domainName name }}
          }}
        }}
        """)
        m = (d.get("data") or {}).get("mod")
        if not m:
            errs = d.get("errors", [])
            return {"error": errs[0]["message"] if errs else "Mod bulunamadı"}

        return {
            "id":           m["modId"],
            "name":         m["name"],
            "summary":      m.get("summary", ""),
            "description":  (m.get("description") or "")[:3000],
            "author":       m.get("author") or (m.get("uploader") or {}).get("name", ""),
            "uploader":     (m.get("uploader") or {}).get("name", ""),
            "version":      m.get("version", ""),
            "downloads":    m.get("downloads", 0),
            "endorsements": m.get("endorsements", 0),
            "status":       m.get("status", ""),
            "category":     m.get("category", ""),
            "picture_url":  m.get("pictureUrl") or m.get("thumbnailUrl") or "",
            "created_at":   m.get("createdAt", ""),
            "updated_at":   m.get("updatedAt", ""),
            "game_id":      game_id,
            "url":          f"{NEXUS_WEB}/{game}/mods/{mod_id}",
        }


@mcp.tool()
async def list_mod_files(game: str, mod_id: int, category: str = "all") -> list[dict]:
    """
    Bir modun indirilebilir dosyalarını listele.

    Args:
        game:     Oyun domain adı
        mod_id:   Mod ID
        category: main | update | optional | miscellaneous | archived | all
    """
    async with _session() as s:
        game_id = await _resolve_game_id(s, game)
        if not game_id:
            return [{"error": f"Oyun bulunamadı: {game}"}]

        d = await _gql(s, f"""
        {{
          modFiles(modId: {mod_id}, gameId: {game_id}) {{
            fileId name version category sizeInBytes
            description date totalDownloads uniqueDownloads uri
          }}
        }}
        """)
        files = (d.get("data") or {}).get("modFiles") or []

        result = []
        for f in files:
            cat = (f.get("category") or "").upper()
            if category != "all" and category.upper() not in cat:
                continue
            size_bytes = int(f.get("sizeInBytes") or 0)
            result.append({
                "id":               f["fileId"],
                "name":             f.get("name", ""),
                "version":          f.get("version", ""),
                "category":         cat,
                "size_bytes":       size_bytes,
                "size_mb":          round(size_bytes / 1024 / 1024, 2),
                "description":      f.get("description", ""),
                "date":             f.get("date", 0),
                "total_downloads":  f.get("totalDownloads", 0),
                "unique_downloads": f.get("uniqueDownloads", 0),
                "filename":         f.get("uri", ""),
                "download_page":    f"{NEXUS_WEB}/{game}/mods/{mod_id}?tab=files&file_id={f['fileId']}",
            })
        return result


@mcp.tool()
async def get_download_url(game: str, mod_id: int, file_id: int) -> dict:
    """
    Bir mod dosyası için CDN indirme URL'sini getir.
    Oturum çerezi ile çalışır, premium gerektirmez.

    Args:
        game:    Oyun domain adı
        mod_id:  Mod ID
        file_id: Dosya ID (list_mod_files'dan alın)
    """
    async with _session() as s:
        cdn = await _get_cdn_url(s, game, mod_id, file_id)
        if cdn:
            return {
                "type": "cdn",
                "url":  cdn,
                "note": "Doğrudan CDN bağlantısı — süreli geçerlidir",
            }
        return {
            "type": "manual",
            "url":  f"{NEXUS_WEB}/{game}/mods/{mod_id}?tab=files&file_id={file_id}",
            "note": "CDN URL alınamadı — tarayıcıda aç",
        }


@mcp.tool()
async def download_file(
    game: str,
    mod_id: int,
    file_id: int,
    dest_dir: str = "downloads",
) -> dict:
    """
    Bir mod dosyasını diske indir (streaming).

    Args:
        game:     Oyun domain adı
        mod_id:   Mod ID
        file_id:  Dosya ID
        dest_dir: Hedef klasör (varsayılan: server.py yanındaki 'downloads/')
    """
    dest = Path(dest_dir)
    if not dest.is_absolute():
        dest = Path(__file__).parent / dest_dir
    dest.mkdir(parents=True, exist_ok=True)

    async with _session(timeout=300) as s:
        cdn = await _get_cdn_url(s, game, mod_id, file_id)
        if not cdn:
            return {
                "success":    False,
                "error":      "CDN URL alınamadı.",
                "manual_url": f"{NEXUS_WEB}/{game}/mods/{mod_id}?tab=files&file_id={file_id}",
            }
        try:
            m = re.search(r"/([^/?]+)\?", cdn)
            fname = unquote(m.group(1)) if m else f"mod{mod_id}_file{file_id}.zip"
            save_path = dest / fname

            r = await s.get(cdn)
            r.raise_for_status()

            cd = r.headers.get("content-disposition", "")
            if cd:
                cdm = re.search(r'filename[^;=\n]*=\s*["\']?([^"\';\n]+)', cd)
                if cdm:
                    fname = cdm.group(1).strip().strip("\"'")
                    save_path = dest / fname

            with open(save_path, "wb") as f:
                f.write(r.content)

            return {
                "success":    True,
                "path":       str(save_path),
                "filename":   fname,
                "size_bytes": len(r.content),
                "size_mb":    round(len(r.content) / 1024 / 1024, 2),
            }
        except Exception as e:
            return {"success": False, "error": str(e)}


@mcp.tool()
async def list_games(query: str = "", limit: int = 20) -> list[dict]:
    """
    NexusMods'taki oyunları listele/ara.

    Args:
        query: İsme göre filtrele (boş = en popüler oyunlar)
        limit: Maksimum sonuç sayısı (max 100)
    """
    limit = min(limit, 100)
    filter_gql = ""
    if query:
        filter_gql = f'filter: {{name: {{value: "{query}", op: WILDCARD}}}}'

    gql_query = f"""
    {{
      games(count: {limit}, {filter_gql}) {{
        nodes {{
          id domainName name
        }}
      }}
    }}
    """
    async with _session() as s:
        d = await _gql(s, gql_query)
        nodes = (d.get("data") or {}).get("games", {}).get("nodes") or []

        # game_id cache'ini güncelle
        for n in nodes:
            if n.get("domainName") and n.get("id"):
                _game_id_cache[n["domainName"]] = int(n["id"])

        return [
            {
                "id":     n["id"],
                "domain": n["domainName"],
                "name":   n["name"],
                "url":    f"{NEXUS_WEB}/{n['domainName']}",
            }
            for n in nodes
        ]

# ── Oturum yönetimi ───────────────────────────────────────────────────────────

@mcp.tool()
async def login() -> dict:
    """
    Gerçek Chrome açarak NexusMods'a giriş yap.
    Giriş tamamlanınca tarayıcı otomatik kapanır ve çerezler kaydedilir.
    """
    import asyncio
    import subprocess
    import tempfile
    import http.client
    import json as _json
    import websockets

    # Chrome yolları
    chrome_candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        Path.home() / r"AppData\Local\Google\Chrome\Application\chrome.exe",
    ]
    chrome_exe = next((str(p) for p in chrome_candidates if Path(p).exists()), None)
    if not chrome_exe:
        return {"success": False, "message": "Chrome bulunamadı"}

    # Ayrı geçici profil — kullanıcının asıl Chrome'una dokunmaz
    tmp_profile = Path(tempfile.gettempdir()) / "nexus_chrome_login"
    tmp_profile.mkdir(exist_ok=True)

    proc = subprocess.Popen([
        chrome_exe,
        "--remote-debugging-port=9222",
        f"--user-data-dir={tmp_profile}",
        "--start-maximized",
        "--no-first-run",
        "--no-default-browser-check",
        "https://www.nexusmods.com",
    ])

    # Chrome'un başlaması için bekle
    await asyncio.sleep(3)

    async def get_ws_url() -> str | None:
        try:
            conn = http.client.HTTPConnection("localhost", 9222, timeout=3)
            conn.request("GET", "/json")
            resp = conn.getresponse()
            targets = _json.loads(resp.read())
            conn.close()
            for t in targets:
                if t.get("type") == "page":
                    return t["webSocketDebuggerUrl"]
        except Exception:
            pass
        return None

    async def get_cookies_via_cdp(ws_url: str) -> list[dict] | None:
        try:
            async with websockets.connect(ws_url, max_size=10_000_000) as ws:
                await ws.send(_json.dumps({"id": 1, "method": "Network.getAllCookies"}))
                msg = _json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
                return msg.get("result", {}).get("cookies", [])
        except Exception:
            return None

    # 5 dakika boyunca her 2 saniyede cookie kontrol et
    logged_in = False
    all_cookies: list[dict] = []

    for _ in range(150):
        if proc.poll() is not None:
            break  # Chrome kapandı

        ws_url = await get_ws_url()
        if ws_url:
            cookies = await get_cookies_via_cdp(ws_url)
            if cookies:
                nexus = [c for c in cookies if "nexusmods" in c.get("domain", "")]
                names = {c["name"] for c in nexus}
                if "nexusmods_session_refresh" in names:
                    all_cookies = nexus
                    logged_in = True
                    break

        await asyncio.sleep(2)

    # Chrome'u kapat
    try:
        proc.terminate()
        await asyncio.sleep(1)
        proc.kill()
    except Exception:
        pass

    if not logged_in or not all_cookies:
        return {"success": False, "message": "Giriş tamamlanamadı veya zaman aşımı"}

    # Playwright cookie formatına çevir (alan adlarını normalize et)
    normalized = []
    for c in all_cookies:
        normalized.append({
            "name":     c.get("name", ""),
            "value":    c.get("value", ""),
            "domain":   c.get("domain", ""),
            "path":     c.get("path", "/"),
            "expires":  c.get("expires", -1),
            "httpOnly": c.get("httpOnly", False),
            "secure":   c.get("secure", False),
            "sameSite": c.get("sameSite", "Lax"),
        })

    COOKIES_PATH.write_text(
        json.dumps(normalized, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return {
        "success":      True,
        "message":      "Login başarılı",
        "cookies_saved": len(normalized),
    }


@mcp.tool()
async def clear_session() -> dict:
    """
    Kaydedilmiş oturum çerezlerini sil.
    Bir sonraki işlemde yeniden giriş gerekir.
    """
    COOKIES_PATH.write_text("[]", encoding="utf-8")
    _game_id_cache.clear()
    return {"success": True, "message": "Oturum temizlendi"}


@mcp.tool()
async def test_session() -> dict:
    """
    Mevcut oturumun geçerli olup olmadığını test et.
    Kullanıcı adı ve oturum durumunu döndürür.
    """
    if not COOKIES_PATH.exists():
        return {"logged_in": False, "reason": "cookies.json bulunamadı"}

    cookies = json.loads(COOKIES_PATH.read_text(encoding="utf-8"))
    if not cookies:
        return {"logged_in": False, "reason": "Çerez dosyası boş"}

    # Kritik çerezlerin varlığını kontrol et
    names = {c["name"] for c in cookies}
    if "nexusmods_session" not in names:
        return {"logged_in": False, "reason": "nexusmods_session çerezi yok"}

    # GraphQL ile oturumu doğrula + kullanıcı adını al
    try:
        async with _session() as s:
            d = await _gql(s, """
            {
              preferences { download dlLocation }
            }
            """)
            if d.get("errors"):
                return {"logged_in": False, "reason": d["errors"][0]["message"]}

            # Kullanıcı adını al
            d2 = await _gql(s, "{ userByName(name: \"\") { name } }")
            # RSC user-session'dan kullanıcı adını çek
            r = await s.get(
                "https://next.nexusmods.com/games",
                headers={"Accept": "text/x-component", "RSC": "1"},
            )
            username_m = re.search(r'"name"\s*:\s*"([^"]+)"\s*,\s*"permissions"', r.text)
            if not username_m:
                username_m = re.search(r'"memberId"\s*:\s*\d+\s*,\s*"membershipRoles"[^}]+"name"\s*:\s*"([^"]+)"', r.text)
            username = username_m.group(1) if username_m else "?"

            prefs = d.get("data", {}).get("preferences", {})
            return {
                "logged_in": True,
                "username": username,
                "download_preference": prefs.get("download", "?"),
                "dl_location": prefs.get("dlLocation", "?"),
                "cookie_count": len(cookies),
            }
    except Exception as e:
        return {"logged_in": False, "reason": str(e)}


# ── Giriş noktası ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    mcp.run()
