#!/usr/bin/env bash
pid_file="$(cd "$(dirname "$0")" && pwd)/.server.pid"

if [ ! -f "$pid_file" ]; then
    echo "Not running"
    exit 0
fi

kill "$(cat "$pid_file")" 2>/dev/null || true
rm "$pid_file"
echo "Server stopped"
