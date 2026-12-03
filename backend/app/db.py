import os
import secrets
import sqlite3
from pathlib import Path

from app.models import Board

# PM_DB_PATH lets the end-to-end tests use a separate database file
DB_PATH = Path(os.environ.get("PM_DB_PATH") or Path(__file__).resolve().parents[1] / "data" / "pm.db")

# Mirrors docs/database-schema.json (a test checks they stay in step).
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS boards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL DEFAULT 'My Board'
);
CREATE TABLE IF NOT EXISTS columns (
    id TEXT PRIMARY KEY,
    board_id INTEGER NOT NULL REFERENCES boards(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    position INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_columns_board_position ON columns(board_id, position);
CREATE TABLE IF NOT EXISTS cards (
    id TEXT PRIMARY KEY,
    column_id TEXT NOT NULL REFERENCES columns(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT '',
    position INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cards_column_position ON cards(column_id, position);
"""

# Seed board: (column title, [(card title, card details), ...])
SEED_COLUMNS = [
    ("Backlog", [
        ("Align roadmap themes", "Draft quarterly themes with impact statements and metrics."),
        ("Gather customer signals", "Review support tags, sales notes, and churn feedback."),
    ]),
    ("Discovery", [
        ("Prototype analytics view", "Sketch initial dashboard layout and key drill-downs."),
    ]),
    ("In Progress", [
        ("Refine status language", "Standardize column labels and tone across the board."),
        ("Design card layout", "Add hierarchy and spacing for scanning dense lists."),
    ]),
    ("Review", [
        ("QA micro-interactions", "Verify hover, focus, and loading states."),
    ]),
    ("Done", [
        ("Ship marketing page", "Final copy approved and asset pack delivered."),
        ("Close onboarding sprint", "Document release notes and share internally."),
    ]),
]


def connect() -> sqlite3.Connection:
    # check_same_thread=False: FastAPI may set up a request's connection and use
    # it on different worker threads; each connection serves one request only.
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def new_id(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(4)}"


def init_db() -> None:
    """Create the database file and tables if missing, and seed an empty one."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = connect()
    try:
        conn.executescript(SCHEMA)
        if conn.execute("SELECT 1 FROM users").fetchone() is None:
            seed(conn)
    finally:
        conn.close()


def seed(conn: sqlite3.Connection) -> None:
    with conn:
        user_id = conn.execute("INSERT INTO users (username) VALUES ('user')").lastrowid
        board_id = conn.execute("INSERT INTO boards (user_id) VALUES (?)", (user_id,)).lastrowid
        columns, cards = [], {}
        for title, seed_cards in SEED_COLUMNS:
            card_ids = []
            for card_title, details in seed_cards:
                card_id = new_id("card")
                cards[card_id] = {"id": card_id, "title": card_title, "details": details}
                card_ids.append(card_id)
            columns.append({"id": new_id("col"), "title": title, "cardIds": card_ids})
        save_board(conn, board_id, Board(columns=columns, cards=cards))


def board_id_for(conn: sqlite3.Connection, username: str) -> int | None:
    row = conn.execute(
        "SELECT boards.id FROM boards JOIN users ON users.id = boards.user_id "
        "WHERE users.username = ?",
        (username,),
    ).fetchone()
    return row["id"] if row else None


def get_board(conn: sqlite3.Connection, board_id: int) -> Board:
    columns = {
        row["id"]: {"id": row["id"], "title": row["title"], "cardIds": []}
        for row in conn.execute(
            "SELECT id, title FROM columns WHERE board_id = ? ORDER BY position", (board_id,)
        )
    }
    cards = {}
    for row in conn.execute(
        "SELECT cards.id, cards.column_id, cards.title, cards.details FROM cards "
        "JOIN columns ON columns.id = cards.column_id "
        "WHERE columns.board_id = ? ORDER BY columns.position, cards.position",
        (board_id,),
    ):
        cards[row["id"]] = {"id": row["id"], "title": row["title"], "details": row["details"]}
        columns[row["column_id"]]["cardIds"].append(row["id"])
    return Board(columns=list(columns.values()), cards=cards)


def save_board(conn: sqlite3.Connection, board_id: int, board: Board) -> None:
    """Replace a board's columns and cards in one transaction (all or nothing)."""
    with conn:
        # Cards are removed with their columns by ON DELETE CASCADE
        conn.execute("DELETE FROM columns WHERE board_id = ?", (board_id,))
        for column_position, column in enumerate(board.columns):
            conn.execute(
                "INSERT INTO columns (id, board_id, title, position) VALUES (?, ?, ?, ?)",
                (column.id, board_id, column.title, column_position),
            )
            for card_position, card_id in enumerate(column.cardIds):
                card = board.cards[card_id]
                conn.execute(
                    "INSERT INTO cards (id, column_id, title, details, position) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (card.id, column.id, card.title, card.details, card_position),
                )
