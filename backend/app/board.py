import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from app import db
from app.auth import current_user
from app.models import Board

router = APIRouter(prefix="/api")


def user_board_id(
    username: str = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_db)
) -> int:
    board_id = db.board_id_for(conn, username)
    if board_id is None:
        raise HTTPException(status_code=404, detail="No board for this user")
    return board_id


@router.get("/board")
def read_board(board_id: int = Depends(user_board_id), conn: sqlite3.Connection = Depends(db.get_db)):
    return db.get_board(conn, board_id)


@router.put("/board")
def replace_board(
    board: Board,
    board_id: int = Depends(user_board_id),
    conn: sqlite3.Connection = Depends(db.get_db),
):
    try:
        db.save_board(conn, board_id, board)
    except sqlite3.IntegrityError:
        # Ids are unique across all boards, so this id belongs to someone else
        raise HTTPException(status_code=409, detail="A card or column id is already in use")
    return db.get_board(conn, board_id)
