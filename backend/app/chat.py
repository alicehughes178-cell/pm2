import sqlite3
from typing import Literal

import openai
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app import ai, db
from app.board import user_board_id
from app.models import Board

router = APIRouter(prefix="/api")

SYSTEM_PROMPT = """You are the assistant inside a Kanban project management app. The user has one board with columns and cards. The current board is given below as JSON: each column lists the ids of its cards in order, and each card has an id, title and details.

Answer the user's question briefly in plain language. Only change the board when the user asks you to. To change it, add operations, which are applied in order:
- create_card: add a card at the end of a column (column_id, title, details)
- update_card: change a card's title and/or details (card_id; use null for anything that should stay the same)
- move_card: move a card to a column at a 0-based position in that column (card_id, column_id, position)
- delete_card: remove a card (card_id)
- rename_column: rename a column (column_id, title)

Use only ids that appear in the board JSON. Never invent ids. If the request is unclear, or refers to a card or column that does not exist, ask a question instead of guessing. If you make no changes, return an empty operations list. In your reply, say what you changed."""


class CreateCard(BaseModel):
    type: Literal["create_card"]
    column_id: str
    title: str
    details: str


class UpdateCard(BaseModel):
    type: Literal["update_card"]
    card_id: str
    title: str | None
    details: str | None


class MoveCard(BaseModel):
    type: Literal["move_card"]
    card_id: str
    column_id: str
    position: int


class DeleteCard(BaseModel):
    type: Literal["delete_card"]
    card_id: str


class RenameColumn(BaseModel):
    type: Literal["rename_column"]
    column_id: str
    title: str


# A plain union, not a discriminated one: Structured Outputs accepts the "anyOf" this
# produces but rejects the "oneOf" that a discriminator produces. Each variant has a
# fixed `type`, so they cannot be confused.
Operation = CreateCard | UpdateCard | MoveCard | DeleteCard | RenameColumn


class AIResponse(BaseModel):
    """What the AI must return (a Structured Output)."""

    reply: str
    operations: list[Operation]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    history: list[ChatMessage] = []


class ChatResponse(BaseModel):
    reply: str
    board: Board


def apply_operations(board: Board, operations: list) -> tuple[Board, list[str]]:
    """Apply the AI's operations in order to a copy of the board.

    An operation that cannot be applied (unknown id, blank title) is skipped and
    described in the returned list; the others still apply.
    """
    data = board.model_dump()
    columns = {column["id"]: column for column in data["columns"]}
    cards = data["cards"]
    skipped = []

    def column_of(card_id):
        return next((c for c in columns.values() if card_id in c["cardIds"]), None)

    for op in operations:
        match op:
            case CreateCard():
                if op.column_id not in columns:
                    skipped.append(f"column {op.column_id} not found")
                elif not op.title.strip():
                    skipped.append("a new card needs a title")
                else:
                    card_id = db.new_id("card")
                    cards[card_id] = {"id": card_id, "title": op.title.strip(), "details": op.details.strip()}
                    columns[op.column_id]["cardIds"].append(card_id)
            case UpdateCard():
                if op.card_id not in cards:
                    skipped.append(f"card {op.card_id} not found")
                elif op.title is not None and not op.title.strip():
                    skipped.append(f"card {op.card_id} cannot have a blank title")
                else:
                    if op.title is not None:
                        cards[op.card_id]["title"] = op.title.strip()
                    if op.details is not None:
                        cards[op.card_id]["details"] = op.details.strip()
            case MoveCard():
                if op.card_id not in cards:
                    skipped.append(f"card {op.card_id} not found")
                elif op.column_id not in columns:
                    skipped.append(f"column {op.column_id} not found")
                else:
                    column_of(op.card_id)["cardIds"].remove(op.card_id)
                    target = columns[op.column_id]["cardIds"]
                    target.insert(max(0, min(op.position, len(target))), op.card_id)
            case DeleteCard():
                if op.card_id not in cards:
                    skipped.append(f"card {op.card_id} not found")
                else:
                    column_of(op.card_id)["cardIds"].remove(op.card_id)
                    del cards[op.card_id]
            case RenameColumn():
                if op.column_id not in columns:
                    skipped.append(f"column {op.column_id} not found")
                elif not op.title.strip():
                    skipped.append(f"column {op.column_id} cannot have a blank title")
                else:
                    columns[op.column_id]["title"] = op.title.strip()

    return Board.model_validate(data), skipped


def build_messages(board: Board, history: list[ChatMessage], message: str) -> list[dict]:
    system = f"{SYSTEM_PROMPT}\n\nCurrent board (JSON):\n{board.model_dump_json()}"
    return [
        {"role": "system", "content": system},
        *[{"role": item.role, "content": item.content} for item in history],
        {"role": "user", "content": message},
    ]


@router.post("/chat")
def chat(
    request: ChatRequest,
    board_id: int = Depends(user_board_id),
    conn: sqlite3.Connection = Depends(db.get_db),
) -> ChatResponse:
    board = db.get_board(conn, board_id)
    try:
        answer = ai.ask_structured(
            build_messages(board, request.history, request.message), AIResponse
        )
    except ai.AIConfigError as error:
        raise HTTPException(status_code=503, detail=str(error))
    except (ai.AIOutputError, openai.OpenAIError):
        raise HTTPException(status_code=502, detail="The AI could not answer. Please try again.")

    reply = answer.reply
    if answer.operations:
        new_board, skipped = apply_operations(board, answer.operations)
        if len(skipped) < len(answer.operations):
            db.save_board(conn, board_id, new_board)
            board = new_board
        if skipped:
            reply += "\n\nI could not make some changes: " + "; ".join(skipped) + "."
    return ChatResponse(reply=reply, board=board)
