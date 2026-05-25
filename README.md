# NexusMods MCP Server

A [Model Context Protocol](https://modelcontextprotocol.io/) server for NexusMods. Lets AI assistants like Claude search mods, fetch details, list files, and download them — without an API key.

## Tools

| Tool | Description |
|------|-------------|
| `search_mods` | Search mods by game and query |
| `list_mods` | Browse a game's mods by sort order |
| `get_mod_details` | Get mod info (author, version, download count, etc.) |
| `list_mod_files` | List downloadable files for a mod |
| `get_download_url` | Get a direct CDN download URL |
| `download_file` | Download a mod file to disk |
| `list_games` | Search games on NexusMods |
| `login` | Open real Chrome, log in, save session cookies |
| `clear_session` | Clear saved session cookies |
| `test_session` | Check whether the current session is valid |

## Setup

### Requirements

- Python 3.12+
- Google Chrome (for `login`)

### Install dependencies

```bash
pip install -r requirements.txt
```

### Register with Claude Code

Add to `.claude/settings.json`:

```json
{
  "mcpServers": {
    "nexusmods": {
      "command": "python",
      "args": ["/path/to/nexus_scraper/server.py"]
    }
  }
}
```

## Authentication

Run `login()` on first use. A Chrome window will open — log into NexusMods, and the browser closes automatically once the session is detected. Cookies are saved to `cookies.json`.

Check your session anytime with `test_session()`.

## How it works

- **Cloudflare bypass:** `curl_cffi` with Chrome TLS fingerprint impersonation (`chrome136`)
- **Data:** NexusMods public GraphQL endpoint at `next.nexusmods.com/api/graphql` — no API key needed
- **Downloads:** CDN URLs extracted from the NexusMods DownloadPopUp widget
- **Login:** Real Chrome launched via subprocess + cookie capture over Chrome DevTools Protocol (CDP)

## Notes

- `cookies.json` contains your personal session — do not commit it
- A free NexusMods account is enough; premium is not required
- Re-run `login()` when your session expires
