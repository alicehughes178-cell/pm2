import json
import os
from types import SimpleNamespace

import openai
import pydantic
import pytest

from app import ai
from app.chat import AIResponse


@pytest.fixture
def fake_ai(monkeypatch):
    """Replaces the model call. Set `.answer` or `.error`; `.calls` records what was sent."""
    state = SimpleNamespace(calls=[], answer=AIResponse(reply="Hello", operations=[]), error=None)

    def fake(messages, text_format, client=None):
        state.calls.append(SimpleNamespace(messages=messages, text_format=text_format))
        if state.error:
            raise state.error
        return state.answer

    monkeypatch.setattr(ai, "ask_structured", fake)
    return state


def answer(reply="Done", *operations):
    return AIResponse.model_validate({"reply": reply, "operations": list(operations)})


def board_of(client):
    return client.get("/api/board").json()


def chat(client, message="Hi", history=None):
    body = {"message": message}
    if history is not None:
        body["history"] = history
    return client.post("/api/chat", json=body)


def column_ids(board):
    return [c["id"] for c in board["columns"]]


# --- access and request validation ----------------------------------------


def test_requires_sign_in_and_does_not_call_the_ai(client, fake_ai):
    assert chat(client).status_code == 401
    assert fake_ai.calls == []


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"message": ""},
        {"history": []},
        {"message": "hi", "history": "nope"},
        {"message": "hi", "history": [{"role": "robot", "content": "x"}]},
        {"message": "hi", "history": [{"role": "user"}]},
    ],
)
def test_bad_requests_are_rejected_without_calling_the_ai(signed_in, fake_ai, body):
    assert signed_in.post("/api/chat", json=body).status_code == 422
    assert fake_ai.calls == []


# --- what is sent to the AI -----------------------------------------------


def test_prompt_has_the_board_the_history_and_the_question(signed_in, fake_ai):
    history = [
        {"role": "user", "content": "first question"},
        {"role": "assistant", "content": "first answer"},
    ]
    chat(signed_in, "second question", history)

    (call,) = fake_ai.calls
    assert call.text_format is AIResponse
    roles = [m["role"] for m in call.messages]
    assert roles == ["system", "user", "assistant", "user"]
    assert [m["content"] for m in call.messages[1:]] == [
        "first question", "first answer", "second question",
    ]

    system = call.messages[0]["content"]
    board = board_of(signed_in)
    assert "Align roadmap themes" in system
    for card_id in board["cards"]:
        assert card_id in system
    for column_id in column_ids(board):
        assert column_id in system
    assert json.dumps(board["columns"][0]["title"]) in system


def test_prompt_works_without_history(signed_in, fake_ai):
    chat(signed_in, "just this")
    assert [m["role"] for m in fake_ai.calls[0].messages] == ["system", "user"]


def test_each_request_sends_the_current_board(signed_in, fake_ai):
    board = board_of(signed_in)
    board["columns"][0]["title"] = "Renamed by hand"
    signed_in.put("/api/board", json=board)
    chat(signed_in)
    assert "Renamed by hand" in fake_ai.calls[0].messages[0]["content"]


def test_the_server_does_not_remember_history(signed_in, fake_ai):
    chat(signed_in, "remember this?", [{"role": "user", "content": "secret earlier text"}])
    chat(signed_in, "and now?")
    assert "secret earlier text" not in json.dumps(fake_ai.calls[1].messages)


# --- replies and board changes --------------------------------------------


def test_reply_without_operations_leaves_the_board_alone(signed_in, fake_ai):
    before = board_of(signed_in)
    fake_ai.answer = answer("There are 8 cards.")
    response = chat(signed_in, "How many cards?")

    assert response.status_code == 200
    assert response.json()["reply"] == "There are 8 cards."
    assert response.json()["board"] == before
    assert board_of(signed_in) == before


def test_response_has_a_reply_and_the_board(signed_in, fake_ai):
    body = chat(signed_in).json()
    assert set(body) == {"reply", "board"}
    assert set(body["board"]) == {"columns", "cards"}


def test_create_card_is_returned_and_saved(signed_in, fake_ai):
    board = board_of(signed_in)
    target = board["columns"][1]["id"]
    fake_ai.answer = answer(
        "Added it.",
        {"type": "create_card", "column_id": target, "title": "Write release notes", "details": "Draft"},
    )
    response = chat(signed_in, "Add a card")

    returned = response.json()["board"]
    new_id = returned["columns"][1]["cardIds"][-1]
    assert returned["cards"][new_id]["title"] == "Write release notes"
    assert board_of(signed_in) == returned  # saved, not just returned


def test_update_move_delete_and_rename_are_saved(signed_in, fake_ai):
    board = board_of(signed_in)
    cols = column_ids(board)
    c_edit, c_move, c_delete = board["columns"][0]["cardIds"][0], board["columns"][0]["cardIds"][1], board["columns"][4]["cardIds"][0]
    fake_ai.answer = answer(
        "All done.",
        {"type": "update_card", "card_id": c_edit, "title": "Edited", "details": None},
        {"type": "move_card", "card_id": c_move, "column_id": cols[3], "position": 0},
        {"type": "delete_card", "card_id": c_delete},
        {"type": "rename_column", "column_id": cols[2], "title": "Doing"},
    )
    response = chat(signed_in, "Do several things")
    assert response.json()["reply"] == "All done."

    saved = board_of(signed_in)
    assert saved["cards"][c_edit]["title"] == "Edited"
    assert saved["cards"][c_edit]["details"] == board["cards"][c_edit]["details"]
    assert saved["columns"][3]["cardIds"][0] == c_move
    assert c_move not in saved["columns"][0]["cardIds"]
    assert c_delete not in saved["cards"]
    assert saved["columns"][2]["title"] == "Doing"


def test_the_change_survives_a_reload_of_the_board(signed_in, fake_ai):
    board = board_of(signed_in)
    fake_ai.answer = answer("ok", {"type": "rename_column", "column_id": column_ids(board)[0], "title": "Ideas"})
    chat(signed_in)
    assert board_of(signed_in)["columns"][0]["title"] == "Ideas"


def test_unknown_ids_are_skipped_and_the_user_is_told(signed_in, fake_ai):
    board = board_of(signed_in)
    real_column = column_ids(board)[0]
    fake_ai.answer = answer(
        "I did it.",
        {"type": "delete_card", "card_id": "card-does-not-exist"},
        {"type": "rename_column", "column_id": real_column, "title": "Kept"},
        {"type": "move_card", "card_id": board["columns"][0]["cardIds"][0], "column_id": "col-nope", "position": 0},
    )
    response = chat(signed_in)

    body = response.json()
    assert response.status_code == 200
    assert "I did it." in body["reply"]
    assert "could not make some changes" in body["reply"]
    assert "card-does-not-exist" in body["reply"]
    assert "col-nope" in body["reply"]
    assert body["board"]["columns"][0]["title"] == "Kept"  # the valid one still applied
    assert board_of(signed_in) == body["board"]
    assert len(body["board"]["cards"]) == len(board["cards"])  # nothing lost


def test_when_every_operation_fails_nothing_changes(signed_in, fake_ai):
    before = board_of(signed_in)
    fake_ai.answer = answer("Done", {"type": "delete_card", "card_id": "ghost"})
    response = chat(signed_in)
    assert "could not make some changes" in response.json()["reply"]
    assert board_of(signed_in) == before


# --- AI problems ----------------------------------------------------------


@pytest.mark.parametrize(
    "error",
    [ai.AIOutputError("unusable"), openai.OpenAIError("provider down")],
)
def test_ai_failures_give_a_clear_error_and_change_nothing(signed_in, fake_ai, error):
    before = board_of(signed_in)
    fake_ai.error = error
    response = chat(signed_in)
    assert response.status_code == 502
    assert "could not answer" in response.json()["detail"]
    assert "provider down" not in response.text  # internal details are not leaked
    assert board_of(signed_in) == before


def test_missing_api_key_is_reported_as_unavailable(signed_in, fake_ai):
    fake_ai.error = ai.AIConfigError("OPENAI_API_KEY is not set. Add it to .env in the project root.")
    response = chat(signed_in)
    assert response.status_code == 503
    assert "OPENAI_API_KEY" in response.json()["detail"]


def test_ai_output_with_an_unknown_operation_is_rejected_by_the_schema():
    with pytest.raises(pydantic.ValidationError):
        AIResponse.model_validate({"reply": "x", "operations": [{"type": "explode_board"}]})


def test_ai_output_missing_a_field_is_rejected_by_the_schema():
    with pytest.raises(pydantic.ValidationError):
        AIResponse.model_validate({"reply": "x", "operations": [{"type": "delete_card"}]})


# --- the real model (skipped without a key; costs API requests) ----------------

needs_key = pytest.mark.skipif(not os.environ.get("OPENAI_API_KEY"), reason="OPENAI_API_KEY is not set")


@needs_key
def test_real_model_creates_a_card(signed_in):
    response = chat(signed_in, "Add a card called 'Write release notes' to the Backlog column.")
    assert response.status_code == 200
    body = response.json()
    assert body["reply"].strip()

    backlog = body["board"]["columns"][0]
    titles = [body["board"]["cards"][i]["title"].lower() for i in backlog["cardIds"]]
    assert any("release notes" in t for t in titles)
    assert board_of(signed_in) == body["board"]  # and it was saved


@needs_key
def test_real_model_answers_a_question_without_changing_the_board(signed_in):
    before = board_of(signed_in)
    response = chat(signed_in, "How many cards are in the Done column? Do not change anything.")
    assert response.status_code == 200
    assert "2" in response.json()["reply"]
    assert board_of(signed_in) == before


@needs_key
def test_real_model_makes_several_changes_in_one_message(signed_in):
    before = board_of(signed_in)
    response = chat(
        signed_in,
        "Rename the Backlog column to 'Ideas' and delete the card 'Align roadmap themes'.",
    )
    assert response.status_code == 200
    after = response.json()["board"]
    assert after["columns"][0]["title"] == "Ideas"
    assert "Align roadmap themes" not in [c["title"] for c in after["cards"].values()]
    assert len(after["cards"]) == len(before["cards"]) - 1


@needs_key
def test_real_model_uses_the_conversation_history(signed_in):
    history = [
        {"role": "user", "content": "I'm going to call my favourite column 'Done'."},
        {"role": "assistant", "content": "Understood, your favourite column is Done."},
    ]
    response = chat(signed_in, "Which column did I say was my favourite? Do not change anything.", history)
    assert response.status_code == 200
    assert "done" in response.json()["reply"].lower()
