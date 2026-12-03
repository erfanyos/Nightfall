# Nightfall Console

**A dark, red-accented web control panel for an installed DaggerConnect 5.x node.** The original DaggerConnect executable, installer and bundled runtime are preserved under `core/`; the web panel operates the installed services/configurations rather than replacing the tunnel core.

## Features

- Dashboard with discovered service inventory, active status and host uptime.
- Start, stop and restart DaggerConnect systemd units.
- JSON/YAML configuration editor for files in `/etc/DaggerConnect`, with timestamped backups and JSON validation.
- Recent service logs from `journalctl`.
- Host details and security guidance.
- Password-protected session, restricted service-name validation, predefined system commands, and local-only binding by default.
- Responsive interface for desktop and mobile.

## Requirements

- Linux x86_64 host with DaggerConnect installed, `systemd`, `systemctl`, and `journalctl`.
- Python 3.10+ and `python3-venv`.
- Permission to read service status/logs and write `/etc/DaggerConnect` when saving configs. For full control, run the app under a dedicated, carefully restricted administrative account or root only on a trusted machine. The web app has powerful host-management capabilities; do not expose it directly to the public internet.

## Install / run

1. Install DaggerConnect using the original installer if it is not installed already. The original files are included in `core/`.
2. Copy `.env.example` to `.env` and set a long, unique `NIGHTFALL_PASSWORD`. Set a stable random `NIGHTFALL_SECRET` too.
3. Install Python venv support if needed, then run:

   ```bash
   cp .env.example .env
   nano .env
   ./run.sh
   ```

4. Open `http://127.0.0.1:8787` on the server, or access it from your computer using an SSH tunnel:

   ```bash
   ssh -L 8787:127.0.0.1:8787 user@YOUR_SERVER
   ```

   Then open `http://127.0.0.1:8787` locally.

The application intentionally refuses to start without `NIGHTFALL_PASSWORD`. It binds to loopback by default. Remote binding is blocked unless `NIGHTFALL_ALLOW_REMOTE=yes` is explicitly set; if enabled, place it behind HTTPS and a firewall/private network. Never run an unauthenticated instance on a public interface.

## Permissions

The app invokes only fixed system commands (`systemctl`, `journalctl`, `hostname`, `uname`, `uptime`, `free`, `df`) and validates service names before acting. Saving config requires write access to `/etc/DaggerConnect`. Do not grant broad sudo access to an untrusted account. For a production deployment, configure a dedicated service account and narrowly scoped sudoers rules for only the needed commands and config directory, then review the exact commands required by your environment.

## Configuration behavior

- Config discovery: `/etc/DaggerConnect/*.json`, `*.yaml`, `*.yml`.
- Saving creates a timestamped sibling backup before replacing the file.
- JSON files are parsed before saving; YAML is saved as text without schema validation.
- Save does **not** automatically restart a service. Review the changes and restart manually from Tunnel Services.
- The UI can only edit config files it discovers. Creating new tunnel profiles still uses the original DaggerConnect installer/core workflow.

## Included upstream files

`core/` contains the supplied DaggerConnect 5.0.0 bundle unchanged. Review its installer and upstream licensing/security posture before deploying. This repository does not reverse engineer or modify the compiled tunnel core.

## Development

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export NIGHTFALL_PASSWORD='choose-a-strong-password'
python app.py
```

Default host: `127.0.0.1`; default port: `8787`.
