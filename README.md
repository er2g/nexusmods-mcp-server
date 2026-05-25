# NexusMods MCP Server

NexusMods için [Model Context Protocol](https://modelcontextprotocol.io/) sunucusu. Claude gibi AI asistanların NexusMods'ta mod araması, detay çekmesi, dosya listesi alması ve indirmesi için kullanılır.

**API key gerekmez.** Oturum çerezleriyle çalışır.

## Özellikler

| Tool | Açıklama |
|------|----------|
| `search_mods` | Oyun ve sorguya göre mod ara |
| `list_mods` | Bir oyunun modlarını gözat (sıralamaya göre) |
| `get_mod_details` | Mod detayları (yazar, versiyon, indirme sayısı vb.) |
| `list_mod_files` | Bir modun indirilebilir dosyalarını listele |
| `get_download_url` | CDN indirme URL'si al |
| `download_file` | Mod dosyasını diske indir |
| `list_games` | NexusMods'taki oyunları ara |
| `login` | Gerçek Chrome açarak oturum aç, çerezleri kaydet |
| `clear_session` | Kaydedilmiş oturumu temizle |
| `test_session` | Mevcut oturumun geçerli olup olmadığını kontrol et |

## Kurulum

### Gereksinimler

- Python 3.12+
- Google Chrome (oturum açma için)

### Bağımlılıklar

```bash
pip install -r requirements.txt
```

### Claude Code ile kullanım

`.claude/settings.json` dosyasına ekle:

```json
{
  "mcpServers": {
    "nexusmods": {
      "command": "python",
      "args": ["C:/path/to/nexus_scraper/server.py"]
    }
  }
}
```

## Oturum Açma

İlk kullanımda `login` tool'unu çağır:

```
login()
```

Chrome açılır → NexusMods'a giriş yap → tarayıcı otomatik kapanır → `cookies.json` oluşturulur.

Oturumu test etmek için:

```
test_session()
```

## Teknik Detaylar

- **Cloudflare bypass:** `curl_cffi` ile Chrome TLS parmak izi taklidi (`chrome136`)
- **Veri kaynağı:** `next.nexusmods.com/api/graphql` (public GraphQL endpoint, API key yok)
- **İndirme:** NexusMods DownloadPopUp widget'ından CDN URL'si alınır
- **Oturum açma:** Subprocess ile gerçek Chrome + Chrome DevTools Protocol (CDP) üzerinden çerez yakalama

## Notlar

- `cookies.json` kişisel oturum verisi içerir, **commit etme**
- İndirme için NexusMods hesabı gerekir (ücretsiz üyelik yeterli, premium gerekmez)
- Çerezlerin süresi dolduğunda `login()` tool'unu tekrar çalıştır
