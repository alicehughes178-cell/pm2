# Scripts

Start and stop scripts for the server. Run from anywhere; paths are resolved from the script location.

- `start.ps1` / `stop.ps1` - Windows (PowerShell)
- `start.sh` / `stop.sh` - Mac and Linux

`start` runs `uv sync`, builds the frontend (`npm ci` if `node_modules` is missing, then `npm run build`) when `frontend/out/index.html` is missing or older than anything in `frontend/src`, `public`, `package.json` or `next.config.ts`, then launches uvicorn in the background on `127.0.0.1:8000` (override with the `PORT` environment variable), and waits until `/api/hello` responds. If the process exits or never responds, it prints an error and exits non-zero. Otherwise it writes the PID to `scripts/.server.pid`. Output goes to `scripts/server.log` (and `server.log.err` on Windows). `stop` kills the PID in that file and removes it.

The `.sh` scripts have not been run yet (developed on Windows).

When running `start.ps1` from a tool or script, redirect its output to a file instead of piping it (for example into `grep`): the background server inherits the pipe, so the pipe never closes and the caller hangs.
