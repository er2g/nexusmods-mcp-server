"""MCP araçlarını doğrudan test eder."""
import asyncio
import sys
sys.path.insert(0, ".")
from server import search_mods, get_mod_details, list_mod_files, get_download_url, download_file, list_games

SEP = "-" * 60

async def main():
    # ── 1. Oyun listesi ───────────────────────────────────────
    print(SEP)
    print("TEST 1: list_games('skyrim')")
    games = await list_games("skyrim", limit=5)
    if games:
        for g in games:
            print(f"  {g.get('domain')} | {g.get('name')}")
        print("OK:", len(games), "oyun bulundu")
    else:
        print("FAIL: oyun bulunamadi")

    # ── 2. Skyrim SE mod arama ────────────────────────────────
    print(SEP)
    print("TEST 2: search_mods('skyrimspecialedition', 'armor', sort='downloads')")
    results = await search_mods("skyrimspecialedition", "armor", sort="downloads")
    if results:
        for r in results[:5]:
            print(f"  [{r['id']}] {r['name'][:50]} | author: {r.get('author','?')}")
        print("OK:", len(results), "sonuc bulundu")
        skyrim_mod_id = int(results[0]["id"])
    else:
        print("FAIL: sonuc bulunamadi")
        skyrim_mod_id = 2212  # CBBE fallback

    # ── 3. Cyberpunk mod arama ────────────────────────────────
    print(SEP)
    print("TEST 3: search_mods('cyberpunk2077', 'weapon')")
    results2 = await search_mods("cyberpunk2077", "weapon", sort="endorsements")
    if results2:
        for r in results2[:3]:
            print(f"  [{r['id']}] {r['name'][:50]}")
        print("OK:", len(results2), "sonuc")
        cp_mod_id = int(results2[0]["id"])
    else:
        print("FAIL veya az sonuc")
        cp_mod_id = None

    # ── 4. Mod detaylari (Skyrim) ─────────────────────────────
    print(SEP)
    print(f"TEST 4: get_mod_details('skyrimspecialedition', {skyrim_mod_id})")
    detail = await get_mod_details("skyrimspecialedition", skyrim_mod_id)
    print(f"  Ad      : {detail.get('name','?')[:60]}")
    print(f"  Yazar   : {detail.get('author','?') or detail.get('uploaded_by','?')}")
    print(f"  Versiyon: {detail.get('version','?')}")
    print(f"  DL      : {detail.get('downloads','?')}")
    print(f"  Endorse : {detail.get('endorsements','?')}")
    print(f"  Ozet    : {str(detail.get('summary',''))[:80]}")
    if detail.get("name"):
        print("OK")
    else:
        print("FAIL: detay alinamadi")

    # ── 5. Dosya listesi ──────────────────────────────────────
    print(SEP)
    print(f"TEST 5: list_mod_files('skyrimspecialedition', {skyrim_mod_id})")
    files = await list_mod_files("skyrimspecialedition", skyrim_mod_id, category="all")
    if files:
        for f in files[:5]:
            print(f"  [file_id={f['id']}] {str(f.get('name') or f.get('file_name','?'))[:40]} | {f.get('size_mb','') or f.get('size','')} MB | {f.get('category','?')}")
        print("OK:", len(files), "dosya bulundu")
        first_file_id = int(files[0]["id"])
    else:
        print("FAIL: dosya bulunamadi")
        first_file_id = None

    # ── 6. Download URL ───────────────────────────────────────
    if first_file_id:
        print(SEP)
        print(f"TEST 6: get_download_url('skyrimspecialedition', {skyrim_mod_id}, {first_file_id})")
        dl = await get_download_url("skyrimspecialedition", skyrim_mod_id, first_file_id)
        print(f"  Tip: {dl.get('type')}")
        if dl.get("type") == "cdn":
            print(f"  URL: {dl['url'][:80]}")
            print("OK: CDN direkt link")
        elif dl.get("type") == "direct":
            print(f"  URL: {dl['urls'][0]['url'][:80]}")
            print("OK: premium direkt link")
        elif dl.get("type") == "slow":
            print(f"  URL   : {str(dl.get('url',''))[:80]}")
            print(f"  Widget: {str(dl.get('widget_url',''))[:80]}")
            print("OK: slow download URL")
        else:
            print(f"  Manuel URL: {dl.get('url','?')[:80]}")
            print("PARTIAL: sadece manuel URL (widget bulunamadi)")

    # ── 7. Cyberpunk detay + dosyalar ────────────────────────
    if cp_mod_id:
        print(SEP)
        print(f"TEST 7: get_mod_details + list_mod_files ('cyberpunk2077', {cp_mod_id})")
        cp_detail = await get_mod_details("cyberpunk2077", cp_mod_id)
        cp_files  = await list_mod_files("cyberpunk2077", cp_mod_id)
        print(f"  Mod : {cp_detail.get('name','?')[:60]}")
        print(f"  Dosya sayisi: {len(cp_files)}")
        for f in cp_files[:3]:
            print(f"    [file_id={f['id']}] {str(f.get('name') or f.get('file_name','?'))[:40]}")
        if cp_detail.get("name"):
            print("OK")
        else:
            print("FAIL")

    print(SEP)
    print("Test tamamlandi.")

asyncio.run(main())
