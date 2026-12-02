#!/usr/bin/env bash
set -e
root="$(cd "$(dirname "$0")/.." && pwd)"
pid_file="$root/scripts/.server.pid"
port="${PORT:-8000}"

if [ -f "$pid_file" ] && kill -0 "$(cat "$pid_file")" 2>/dev/null; then
    echo "Already running. Stop it first with scripts/stop.sh"
    exit 1
fi

uv sync --project "$root/backend"

# Build the frontend if it has not been built or the source is newer
frontend="$root/frontend"
index="$frontend/out/index.html"
if [ ! -f "$index" ] || [ -n "$(find "$frontend/src" "$frontend/public" "$frontend/package.json" "$frontend/next.config.ts" -newer "$index" -print -quit)" ]; then
    (cd "$frontend" && { [ -d node_modules ] || npm ci; } && npm run build)
fi

cd "$root/backend"
nohup .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port "$port" \
    > "$root/scripts/server.log" 2>&1 &
pid=$!
ready=""
for _ in $(seq 30); do
    kill -0 "$pid" 2>/dev/null || break
    if curl -sf "http://127.0.0.1:$port/api/hello" > /dev/null; then ready=1; break; fi
    sleep 0.5
done
if [ -z "$ready" ]; then
    kill "$pid" 2>/dev/null || true
    echo "Server failed to start. See scripts/server.log"
    exit 1
fi
echo "$pid" > "$pid_file"
echo "Server started on http://localhost:$port (PID $pid)"
