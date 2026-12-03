import copy
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import db
from app.auth import sessions
from app.main import app

LOGIN = {"username": "user", "password": "password"}


def get_board(client):
    response = client.get("/api/board")
    assert response.status_code == 200
    return response.json()


def put_board(client, board):
    return client.put("/api/board", json=board)


def titles(board, column_index):
    column = board["columns"][column_index]
    return [board["cards"][card_id]["title"] for card_id in column["cardIds"]]


# --- access ---------------------------------------------------------------


def test_get_requires_sign_in(client):
    assert client.get("/api/board").status_code == 401


def test_put_requires_sign_in(client):
    assert client.put("/api/board", json={"columns": [], "cards": {}}).status_code == 401


def test_board_is_unavailable_after_sign_out(signed_in):
    signed_in.post("/api/logout")
    assert signed_in.get("/api/board").status_code == 401


# --- reading --------------------------------------------------------------


def test_get_returns_the_seeded_board(signed_in):
    board = get_board(signed_in)
    assert [c["title"] for c in board["columns"]] == [
        "Backlog", "Discovery", "In Progress", "Review", "Done",
    ]
    assert len(board["cards"]) == 8
    assert titles(board, 0) == ["Align roadmap themes", "Gather customer signals"]
    for column in board["columns"]:
        for card_id in column["cardIds"]:
            assert board["cards"][card_id]["id"] == card_id


def test_get_twice_gives_the_same_board(signed_in):
    assert get_board(signed_in) == get_board(signed_in)


# --- changes persist ------------------------------------------------------


def test_rename_column_persists(signed_in):
    board = get_board(signed_in)
    board["columns"][0]["title"] = "Ideas"
    assert put_board(signed_in, board).status_code == 200
    assert get_board(signed_in)["columns"][0]["title"] == "Ideas"


def test_column_title_can_be_empty(signed_in):
    board = get_board(signed_in)
    board["columns"][0]["title"] = ""
    assert put_board(signed_in, board).status_code == 200
    assert get_board(signed_in)["columns"][0]["title"] == ""


def test_add_card_persists(signed_in):
    board = get_board(signed_in)
    board["cards"]["card-new"] = {"id": "card-new", "title": "Fresh", "details": "Notes"}
    board["columns"][1]["cardIds"].append("card-new")
    assert put_board(signed_in, board).status_code == 200

    saved = get_board(signed_in)
    assert titles(saved, 1) == ["Prototype analytics view", "Fresh"]
    assert saved["cards"]["card-new"]["details"] == "Notes"


def test_edit_card_persists(signed_in):
    board = get_board(signed_in)
    card_id = board["columns"][0]["cardIds"][0]
    board["cards"][card_id]["title"] = "Renamed"
    board["cards"][card_id]["details"] = "Changed"
    assert put_board(signed_in, board).status_code == 200

    saved = get_board(signed_in)["cards"][card_id]
    assert (saved["title"], saved["details"]) == ("Renamed", "Changed")


def test_delete_card_persists(signed_in):
    board = get_board(signed_in)
    card_id = board["columns"][0]["cardIds"].pop(0)
    del board["cards"][card_id]
    assert put_board(signed_in, board).status_code == 200

    saved = get_board(signed_in)
    assert card_id not in saved["cards"]
    assert titles(saved, 0) == ["Gather customer signals"]


def test_move_card_to_another_column_persists(signed_in):
    board = get_board(signed_in)
    card_id = board["columns"][0]["cardIds"].pop(0)
    board["columns"][4]["cardIds"].insert(0, card_id)
    assert put_board(signed_in, board).status_code == 200

    saved = get_board(signed_in)
    assert titles(saved, 0) == ["Gather customer signals"]
    assert titles(saved, 4) == ["Align roadmap themes", "Ship marketing page", "Close onboarding sprint"]


def test_reorder_within_a_column_persists(signed_in):
    board = get_board(signed_in)
    board["columns"][0]["cardIds"].reverse()
    assert put_board(signed_in, board).status_code == 200
    assert titles(get_board(signed_in), 0) == ["Gather customer signals", "Align roadmap themes"]


def test_card_with_empty_details_persists(signed_in):
    board = get_board(signed_in)
    card_id = board["columns"][0]["cardIds"][0]
    board["cards"][card_id]["details"] = ""
    assert put_board(signed_in, board).status_code == 200
    assert get_board(signed_in)["cards"][card_id]["details"] == ""


def test_column_can_be_emptied(signed_in):
    board = get_board(signed_in)
    for card_id in board["columns"][0]["cardIds"]:
        del board["cards"][card_id]
    board["columns"][0]["cardIds"] = []
    assert put_board(signed_in, board).status_code == 200
    assert get_board(signed_in)["columns"][0]["cardIds"] == []


def test_put_returns_the_saved_board(signed_in):
    board = get_board(signed_in)
    board["columns"][2]["title"] = "Doing"
    response = put_board(signed_in, board)
    assert response.json() == get_board(signed_in)


def test_saving_the_same_board_twice_is_harmless(signed_in):
    board = get_board(signed_in)
    put_board(signed_in, board)
    put_board(signed_in, board)
    assert get_board(signed_in) == board


def test_changes_survive_a_server_restart_and_a_new_sign_in(db_path):
    with TestClient(app) as first:
        sessions.clear()
        first.post("/api/login", json=LOGIN)
        board = get_board(first)
        board["columns"][0]["title"] = "Persisted"
        put_board(first, board)

    sessions.clear()  # a restart loses sessions, but not the database file
    with TestClient(app) as second:
        assert second.get("/api/board").status_code == 401
        second.post("/api/login", json=LOGIN)
        assert get_board(second)["columns"][0]["title"] == "Persisted"


def test_deleting_the_database_file_gives_the_default_board_again(db_path):
    with TestClient(app) as first:
        sessions.clear()
        first.post("/api/login", json=LOGIN)
        board = get_board(first)
        board["columns"][0]["title"] = "Changed"
        put_board(first, board)

    db_path.unlink()
    sessions.clear()
    with TestClient(app) as second:
        second.post("/api/login", json=LOGIN)
        assert get_board(second)["columns"][0]["title"] == "Backlog"


# --- invalid payloads -----------------------------------------------------


@pytest.fixture
def valid_board(signed_in):
    return get_board(signed_in)


def assert_rejected_and_unchanged(client, payload):
    before = get_board(client)
    response = client.put("/api/board", json=payload)
    assert response.status_code == 422
    assert get_board(client) == before


def test_empty_body_is_rejected(signed_in):
    assert_rejected_and_unchanged(signed_in, {})


def test_missing_cards_is_rejected(signed_in, valid_board):
    del valid_board["cards"]
    assert_rejected_and_unchanged(signed_in, valid_board)


def test_wrong_types_are_rejected(signed_in):
    assert_rejected_and_unchanged(signed_in, {"columns": "nope", "cards": []})


def test_non_json_body_is_rejected(signed_in):
    response = signed_in.put("/api/board", content="not json", headers={"Content-Type": "application/json"})
    assert response.status_code == 422


def test_card_missing_a_field_is_rejected(signed_in, valid_board):
    card_id = valid_board["columns"][0]["cardIds"][0]
    del valid_board["cards"][card_id]["details"]
    assert_rejected_and_unchanged(signed_in, valid_board)


def test_empty_card_title_is_rejected(signed_in, valid_board):
    card_id = valid_board["columns"][0]["cardIds"][0]
    valid_board["cards"][card_id]["title"] = ""
    assert_rejected_and_unchanged(signed_in, valid_board)


def test_card_key_that_differs_from_its_id_is_rejected(signed_in, valid_board):
    card_id = valid_board["columns"][0]["cardIds"][0]
    valid_board["cards"][card_id]["id"] = "something-else"
    assert_rejected_and_unchanged(signed_in, valid_board)


def test_column_listing_an_unknown_card_is_rejected(signed_in, valid_board):
    valid_board["columns"][0]["cardIds"].append("card-ghost")
    assert_rejected_and_unchanged(signed_in, valid_board)


def test_card_not_placed_in_any_column_is_rejected(signed_in, valid_board):
    valid_board["cards"]["card-orphan"] = {"id": "card-orphan", "title": "Lost", "details": ""}
    assert_rejected_and_unchanged(signed_in, valid_board)


def test_card_listed_in_two_columns_is_rejected(signed_in, valid_board):
    card_id = valid_board["columns"][0]["cardIds"][0]
    valid_board["columns"][1]["cardIds"].append(card_id)
    assert_rejected_and_unchanged(signed_in, valid_board)


def test_card_listed_twice_in_one_column_is_rejected(signed_in, valid_board):
    card_id = valid_board["columns"][0]["cardIds"][0]
    valid_board["columns"][0]["cardIds"].append(card_id)
    assert_rejected_and_unchanged(signed_in, valid_board)


def test_duplicate_column_ids_are_rejected(signed_in, valid_board):
    bad = copy.deepcopy(valid_board)
    bad["columns"][1]["id"] = bad["columns"][0]["id"]
    assert_rejected_and_unchanged(signed_in, bad)


def test_column_and_card_sharing_an_id_are_rejected(signed_in, valid_board):
    card_id = valid_board["columns"][0]["cardIds"][0]
    valid_board["columns"][1]["id"] = card_id
    assert_rejected_and_unchanged(signed_in, valid_board)


# --- ids owned by someone else -------------------------------------------


def test_reusing_another_boards_card_id_is_a_conflict_and_changes_nothing(signed_in, db_path):
    conn = sqlite3.connect(db_path)
    with conn:
        user_id = conn.execute("INSERT INTO users (username) VALUES ('other')").lastrowid
        board_id = conn.execute("INSERT INTO boards (user_id) VALUES (?)", (user_id,)).lastrowid
        conn.execute("INSERT INTO columns VALUES ('col-other', ?, 'Theirs', 0)", (board_id,))
        conn.execute("INSERT INTO cards VALUES ('card-other', 'col-other', 'Secret', '', 0)")
    conn.close()

    board = get_board(signed_in)
    board["cards"]["card-other"] = {"id": "card-other", "title": "Stolen", "details": ""}
    board["columns"][0]["cardIds"].append("card-other")

    before = get_board(signed_in)
    assert put_board(signed_in, board).status_code == 409
    assert get_board(signed_in) == before

    conn = sqlite3.connect(db_path)
    assert conn.execute("SELECT title FROM cards WHERE id = 'card-other'").fetchone() == ("Secret",)
    conn.close()
