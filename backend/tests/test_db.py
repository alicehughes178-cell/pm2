import json
import sqlite3
from pathlib import Path

import pytest

from app import db
from app.models import Board

SCHEMA_JSON = Path(__file__).resolve().parents[2] / "docs" / "database-schema.json"


def rows(sql, *args):
    conn = db.connect()
    try:
        return [tuple(r) for r in conn.execute(sql, args).fetchall()]
    finally:
        conn.close()


def one_card_board(card_id="card-a", column_id="col-a", title="Task"):
    return Board(
        columns=[{"id": column_id, "title": "Col", "cardIds": [card_id]}],
        cards={card_id: {"id": card_id, "title": title, "details": ""}},
    )


def add_user_with_board(username):
    conn = db.connect()
    with conn:
        user_id = conn.execute("INSERT INTO users (username) VALUES (?)", (username,)).lastrowid
        board_id = conn.execute("INSERT INTO boards (user_id) VALUES (?)", (user_id,)).lastrowid
    conn.close()
    return board_id


def test_init_creates_missing_file_folder_and_seed(db_path):
    assert not db_path.parent.exists()
    db.init_db()
    assert db_path.exists()

    assert rows("SELECT username FROM users") == [("user",)]
    assert rows("SELECT title FROM boards") == [("My Board",)]
    assert [r[0] for r in rows("SELECT title FROM columns ORDER BY position")] == [
        "Backlog", "Discovery", "In Progress", "Review", "Done",
    ]
    counts = rows(
        "SELECT columns.title, COUNT(cards.id) FROM columns "
        "LEFT JOIN cards ON cards.column_id = columns.id "
        "GROUP BY columns.id ORDER BY columns.position"
    )
    assert counts == [("Backlog", 2), ("Discovery", 1), ("In Progress", 2), ("Review", 1), ("Done", 2)]


def test_seeded_positions_are_contiguous_from_zero(db_path):
    db.init_db()
    assert [r[0] for r in rows("SELECT position FROM columns ORDER BY position")] == [0, 1, 2, 3, 4]
    for (column_id,) in rows("SELECT id FROM columns"):
        positions = [r[0] for r in rows(
            "SELECT position FROM cards WHERE column_id = ? ORDER BY position", column_id
        )]
        assert positions == list(range(len(positions)))


def test_init_twice_keeps_existing_data(db_path):
    db.init_db()
    conn = db.connect()
    board_id = db.board_id_for(conn, "user")
    db.save_board(conn, board_id, one_card_board())
    conn.close()

    db.init_db()

    assert rows("SELECT COUNT(*) FROM users") == [(1,)]
    assert rows("SELECT id FROM cards") == [("card-a",)]


def test_deleting_the_file_recreates_the_seed(db_path):
    db.init_db()
    db_path.unlink()
    db.init_db()
    assert rows("SELECT COUNT(*) FROM cards") == [(8,)]


def test_foreign_keys_are_enforced_on_connections(db_path):
    db.init_db()
    conn = db.connect()
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO boards (user_id) VALUES (999)")
    conn.close()


def test_tables_match_the_documented_schema(db_path):
    db.init_db()
    documented = json.loads(SCHEMA_JSON.read_text())
    conn = db.connect()
    for table in documented["tables"]:
        info = conn.execute(f"PRAGMA table_info({table['name']})").fetchall()
        actual = {r["name"]: (r["type"], bool(r["pk"])) for r in info}
        expected = {c["name"]: (c["type"], bool(c.get("primaryKey"))) for c in table["columns"]}
        assert actual == expected, table["name"]
        index_names = {r["name"] for r in conn.execute(f"PRAGMA index_list({table['name']})")}
        for index in table["indexes"]:
            assert index["name"] in index_names
    conn.close()


def test_get_board_returns_columns_and_cards_in_order(db_path):
    db.init_db()
    conn = db.connect()
    board = db.get_board(conn, db.board_id_for(conn, "user"))
    conn.close()
    assert [c.title for c in board.columns] == ["Backlog", "Discovery", "In Progress", "Review", "Done"]
    assert [board.cards[i].title for i in board.columns[0].cardIds] == [
        "Align roadmap themes", "Gather customer signals",
    ]
    assert len(board.cards) == 8


def test_save_board_replaces_and_rewrites_positions(db_path):
    db.init_db()
    conn = db.connect()
    board_id = db.board_id_for(conn, "user")
    board = Board(
        columns=[
            {"id": "col-1", "title": "One", "cardIds": ["c-3", "c-1"]},
            {"id": "col-2", "title": "Two", "cardIds": ["c-2"]},
        ],
        cards={n: {"id": n, "title": n, "details": ""} for n in ("c-1", "c-2", "c-3")},
    )
    db.save_board(conn, board_id, board)
    conn.close()

    assert rows("SELECT id, position FROM columns ORDER BY position") == [("col-1", 0), ("col-2", 1)]
    assert rows("SELECT id, column_id, position FROM cards ORDER BY column_id, position") == [
        ("c-3", "col-1", 0), ("c-1", "col-1", 1), ("c-2", "col-2", 0),
    ]


def test_users_do_not_see_each_others_boards(db_path):
    db.init_db()
    other_board = add_user_with_board("other")
    conn = db.connect()
    mine = db.board_id_for(conn, "user")
    db.save_board(conn, other_board, one_card_board("card-x", "col-x", "Theirs"))

    assert db.get_board(conn, mine).columns[0].title == "Backlog"
    assert list(db.get_board(conn, other_board).cards) == ["card-x"]
    assert "card-x" not in db.get_board(conn, mine).cards
    conn.close()


def test_saving_one_users_board_leaves_the_other_untouched(db_path):
    db.init_db()
    other_board = add_user_with_board("other")
    conn = db.connect()
    mine = db.board_id_for(conn, "user")
    before = db.get_board(conn, mine)
    db.save_board(conn, other_board, one_card_board("card-x", "col-x"))
    assert db.get_board(conn, mine) == before
    conn.close()


def test_id_clash_with_another_users_card_fails_and_keeps_old_board(db_path):
    db.init_db()
    other_board = add_user_with_board("other")
    conn = db.connect()
    mine = db.board_id_for(conn, "user")
    db.save_board(conn, other_board, one_card_board("card-x", "col-x"))
    before = db.get_board(conn, mine)

    with pytest.raises(sqlite3.IntegrityError):
        db.save_board(conn, mine, one_card_board("card-x", "col-mine"))

    assert db.get_board(conn, mine) == before  # rolled back, not half-saved
    conn.close()


def test_deleting_a_user_removes_their_board_columns_and_cards(db_path):
    db.init_db()
    conn = db.connect()
    with conn:
        conn.execute("DELETE FROM users WHERE username = 'user'")
    conn.close()
    assert rows("SELECT COUNT(*) FROM boards") == [(0,)]
    assert rows("SELECT COUNT(*) FROM columns") == [(0,)]
    assert rows("SELECT COUNT(*) FROM cards") == [(0,)]
