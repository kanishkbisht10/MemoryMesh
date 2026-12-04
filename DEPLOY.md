# MemoryMesh Deployment Guide

Free, persistent, conflict-aware deployment options for **MemoryMesh v3.1** (React SPA + FastAPI REST API + SQLite WAL + pre-cached Hugging Face models).

---

## 1. Measured Memory Footprint (`scripts/measure_memory.py`)

Measured directly with `psutil` on Windows Python 3.11:

| Mode | Loaded Models | Baseline RSS | Loaded RSS | Delta | Recommended Host |
|---|---|---:|---:|---:|---|
| **Full Mode** (`LITE_MODE=false`) | `all-MiniLM-L6-v2` + `ms-marco-MiniLM-L-6-v2` + `nli-deberta-v3-base` | 60.6 MB | **1,490.2 MB** | +1,429.6 MB | Oracle Cloud Always Free ARM (24 GB), HF Space (16 GB), Laptop |
| **Lite Mode** (`LITE_MODE=true`) | `all-MiniLM-L6-v2` only (hybrid BM25 + dense; deterministic NLI) | 61.0 MB | **570.0 MB** | +509.0 MB | Small VMs (1 GB RAM) or constrained containers |

---

## 2. Option A (Recommended): Oracle Cloud Always Free ARM VM (`Docker Compose + Caddy HTTPS`)

Oracle Cloud’s Always Free ARM tier (`VM.Standard.A1.Flex`, up to 4 OCPUs / 24 GB RAM in supported home regions) gives persistent block storage and enough RAM for all three PyTorch models without spin-down. Always verify current Always Free eligibility and set a billing budget alert before launching.

### Step 1 — Provision VM & Open Ports (User Console / SSH)
1. Create an Oracle Cloud **Ubuntu 22.04 / 24.04 aarch64 (ARM64)** Always Free instance (`VM.Standard.A1.Flex`).
2. In your **VCN Security List / Network Security Group**, allow ingress TCP `22` (SSH), `80` (HTTP), and `443` (HTTPS).
3. Point a free domain (e.g. DuckDNS `yourname.duckdns.org`) to the VM’s public IP.
4. SSH in and install Docker Engine + Compose plugin + firewall:
   ```bash
   sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 ufw
   sudo usermod -aG docker "$USER"
   sudo ufw allow OpenSSH && sudo ufw allow 80 && sudo ufw allow 443 && sudo ufw --force enable
   ```
   *(Reconnect SSH so group membership refreshes.)*

### Step 2 — Configure Environment & Start Stack
```bash
git clone https://github.com/kanishkbisht10/MemoryMesh.git
cd MemoryMesh
cp .env.example .env
```
Edit `.env` cleanly (`nano .env`):
- Set `DOMAIN=yourname.duckdns.org` (enables automatic Caddy HTTPS; leave `DOMAIN=:80` for plain HTTP IP access).
- Set `DEMO_MODE=true` for a public demo URL (resets `DB_PATH` from `/app/seed/demo.db` on startup, blocks unauthenticated write endpoints with `403`, enforces `60 req/min` per-IP rate limiting and `1 MB` payload limits).
- Optionally set `API_KEY=<strong-random-token>` if you want authenticated writes via `X-API-Key`, and add `GEMINI_API_KEY` / `GROQ_API_KEY` if you want live LLM extraction enabled.

Launch detached:
```bash
docker compose up -d --build
```
Monitor initial startup and verify `/health` + `/ask`:
```bash
docker compose logs -f memorymesh
python3 -m scripts.smoke_test --base-url https://yourname.duckdns.org
```

### Step 3 — Persistent Volume Backups
Back up SQLite WAL database + caches safely into `./backups/` via:
```bash
bash scripts/backup_volume.sh ./backups
```

---

## 3. Option B (Zero-Signup Hackathon Fallback): Local Machine + Cloudflare Tunnel

Run everything on your own machine with zero cloud setup and expose a temporary public HTTPS URL for live judging:

1. Build the frontend and ensure `.venv` works locally:
   ```powershell
   npm --prefix frontend install
   npm --prefix frontend run build
   .\.venv\Scripts\python.exe -m scripts.build_demo
   ```
2. Start the server cleanly with demo safety enabled:
   ```powershell
   $env:DEMO_MODE="true"
   $env:HOST="127.0.0.1"
   $env:PORT="8000"
   .\.venv\Scripts\python.exe -m memorymesh.api
   ```
3. In a second terminal, launch Cloudflare Quick Tunnel (`cloudflared`):
   ```powershell
   cloudflared tunnel --url http://127.0.0.1:8000
   ```
4. Verify your public `*.trycloudflare.com` URL before presenting:
   ```powershell
   .\.venv\Scripts\python.exe -m scripts.smoke_test --base-url https://<your-tunnel>.trycloudflare.com
   ```

---

## 4. Option C: Hugging Face Docker Space (Check Account Plan)

Hugging Face CPU Spaces provide **16 GB RAM**, though custom Docker Spaces require checking current Space creation eligibility on your account:

1. Create a new **Docker** Space and push this repo (including the root `Dockerfile`).
2. Add Space Variables in **Settings -> Variables & secrets**:
   - `PORT=7860` (Hugging Face Spaces route traffic to port `7860`)
   - `DEMO_MODE=true`
   - `ALLOWED_ORIGINS=https://<user>-<space>.hf.space`
   - Add `API_KEY`, `GEMINI_API_KEY`, or `GROQ_API_KEY` as **Secrets** if needed.
3. Update Docker Space `app_port: 7860` in Space metadata or pass `PORT=7860` cleanly (`memorymesh.api:run_api` honors `HOST` and `PORT`; or override CMD with `uvicorn memorymesh.api:app --host 0.0.0.0 --port 7860`).
4. Note that ephemeral Space containers reset local disk on sleep unless persistent storage is attached — with `DEMO_MODE=true`, `/app/seed/demo.db` restores cleanly on every boot.

---

## 5. Separating Frontend Static Hosting (Optional)

If you host `frontend/dist` separately on Vercel, Netlify, or Cloudflare Pages:
1. Build with your backend URL:
   ```bash
   VITE_API_BASE_URL=https://api.yourdomain.com npm --prefix frontend run build
   ```
   *(Or inject `window.__MEMORYMESH_CONFIG__ = { API_BASE_URL: "https://api.yourdomain.com" }` at runtime before loading the bundle.)*
2. On the backend, set `ALLOWED_ORIGINS=https://your-frontend.vercel.app` in `.env` so FastAPI CORS permits browser calls.
