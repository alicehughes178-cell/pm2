# Project Management App

Kanban board with an AI chat sidebar. FastAPI backend serves the Next.js frontend. Runs locally.

## Run

Windows: `scripts/start.ps1`, stop with `scripts/stop.ps1`
Mac / Linux: `scripts/start.sh`, stop with `scripts/stop.sh`

Then open http://localhost:8000. Set the `PORT` environment variable to use a different port.

## Tests

Backend: `cd backend && uv run pytest`
