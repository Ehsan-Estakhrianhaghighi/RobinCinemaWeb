# Robin Cinema Web — prototype
For videos you own or have permission to redistribute. GitHub holds source only.

## Windows setup (PowerShell)
Install Python and Git. Clone this repository and enter its folder.
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:TG_API_ID="your API ID"
$env:TG_API_HASH="your API hash"
$env:TG_CHANNEL="-100..."
.\.venv\Scripts\python.exe server.py telegram-login
.\.venv\Scripts\python.exe server.py add-user
.\.venv\Scripts\python.exe -m uvicorn server:app --host 127.0.0.1 --port 8000 --no-access-log
```
Get your API credentials at https://my.telegram.org/apps. Use your own private channel ID and an authorized account. Never commit credentials or the session file. To remove a user run server.py remove-user.

Enable GitHub Pages in Settings > Pages > Deploy from a branch > main > /docs. The frontend requires an HTTPS backend reachable by viewers. For local testing serve docs on localhost and set WEB_ORIGIN to its exact origin before starting the backend; browser security may prevent GitHub Pages from reaching localhost. For remote use configure a trusted HTTPS reverse proxy and firewall; do not expose plain HTTP or log playback ticket URLs.

## Scope and limitations
This is an untested starter, not production-ready. It lists the latest 500 channel messages with MP4 files, uses captions as titles, and downloads each selected video fully into local cache before playback. Browser-compatible codecs are required. Cached files persist until manually removed; monitor disk usage. No TMDB posters, genre filters, registration or graphical admin dashboard yet. Users are provisioned by command line. In-memory sessions and playback tickets disappear on restart. Add global rate limiting, cache eviction, durable session management, expiry cleanup and production security review before public deployment. No Telegram credentials or movies have been configured.
