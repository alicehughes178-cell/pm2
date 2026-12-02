# Scripts

Start and stop scripts for the server. Run from anywhere; paths are resolved from the script location.

- `start.ps1` / `stop.ps1` - Windows (PowerShell)
- `start.sh` / `stop.sh` - Mac and Linux

`start` runs `uv sync`, launches uvicorn in the background on `127.0.0.1:8000` (override with the `PORT` environment variable), and waits until `/api/hello` responds. If the process exits or never responds, it prints an error and exits non-zero. Otherwise it writes the PID to `scripts/.server.pid`. Output goes to `scripts/server.log` (and `server.log.err` on Windows). `stop` kills the PID in that file and removes it.

The `.sh` scripts have not been run yet (developed on Windows).
