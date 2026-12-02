from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend" / "out"

app = FastAPI()


@app.get("/api/hello")
def hello():
    return {"message": "Hello from the API"}


# Mounted last so /api routes take precedence. check_dir=False lets the app
# import (and API tests run) before the frontend has been built.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True, check_dir=False), name="frontend")
