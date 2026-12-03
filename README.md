# Project Management App

Kanban board with an AI chat sidebar. FastAPI backend serves the Next.js frontend. Runs locally.

## Run

Windows: `scripts/start.ps1`, stop with `scripts/stop.ps1`
Mac / Linux: `scripts/start.sh`, stop with `scripts/stop.sh`

The first run installs frontend dependencies and builds the frontend, which takes a minute. Then open http://localhost:8000. Set the `PORT` environment variable to use a different port.

## Tests

Backend: `cd backend && uv run pytest`
Frontend unit: `cd frontend && npm run test:unit`
End to end: `cd frontend && npm run test:e2e` (uses its own server on port 8100 and its own database; set `PLAYWRIGHT_CHANNEL=msedge` to use Edge)
