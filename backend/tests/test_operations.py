import pytest

from app.chat import (
    CreateCard,
    DeleteCard,
    MoveCard,
    RenameColumn,
    UpdateCard,
    apply_operations,
)
from app.models import Board


@pytest.fixture
def board():
    return Board(
        columns=[
            {"id": "col-a", "title": "Backlog", "cardIds": ["c1", "c2"]},
            {"id": "col-b", "title": "Doing", "cardIds": ["c3"]},
            {"id": "col-c", "title": "Done", "cardIds": []},
        ],
        cards={
            "c1": {"id": "c1", "title": "One", "details": "first"},
            "c2": {"id": "c2", "title": "Two", "details": "second"},
            "c3": {"id": "c3", "title": "Three", "details": "third"},
        },
    )


def column(board, column_id):
    return next(c for c in board.columns if c.id == column_id)


def card_ids(board, column_id):
    return column(board, column_id).cardIds


def create(column_id="col-a", title="New", details="d"):
    return CreateCard(type="create_card", column_id=column_id, title=title, details=details)


def update(card_id="c1", title=None, details=None):
    return UpdateCard(type="update_card", card_id=card_id, title=title, details=details)


def move(card_id="c1", column_id="col-b", position=0):
    return MoveCard(type="move_card", card_id=card_id, column_id=column_id, position=position)


def delete(card_id="c1"):
    return DeleteCard(type="delete_card", card_id=card_id)


def rename(column_id="col-a", title="Renamed"):
    return RenameColumn(type="rename_column", column_id=column_id, title=title)


def test_no_operations_changes_nothing(board):
    result, skipped = apply_operations(board, [])
    assert result == board
    assert skipped == []


def test_the_original_board_is_not_modified(board):
    before = board.model_copy(deep=True)
    apply_operations(board, [create(), delete("c2"), rename()])
    assert board == before


# --- create_card ----------------------------------------------------------


def test_create_card_is_added_at_the_end_with_a_new_id(board):
    result, skipped = apply_operations(board, [create("col-a", "Write notes", "Draft them")])
    assert skipped == []
    new_id = card_ids(result, "col-a")[-1]
    assert new_id not in ("c1", "c2")
    assert new_id.startswith("card-")
    assert result.cards[new_id].model_dump() == {"id": new_id, "title": "Write notes", "details": "Draft them"}
    assert card_ids(result, "col-a")[:2] == ["c1", "c2"]


def test_create_card_in_an_empty_column(board):
    result, _ = apply_operations(board, [create("col-c")])
    assert len(card_ids(result, "col-c")) == 1


def test_create_card_trims_whitespace(board):
    result, _ = apply_operations(board, [create(title="  Spaced  ", details="  text ")])
    new = result.cards[card_ids(result, "col-a")[-1]]
    assert (new.title, new.details) == ("Spaced", "text")


def test_two_created_cards_get_different_ids(board):
    result, _ = apply_operations(board, [create(title="A"), create(title="B")])
    ids = card_ids(result, "col-a")[2:]
    assert len(set(ids)) == 2
    assert [result.cards[i].title for i in ids] == ["A", "B"]


def test_create_card_in_unknown_column_is_skipped(board):
    result, skipped = apply_operations(board, [create("col-missing")])
    assert result == board
    assert skipped == ["column col-missing not found"]


@pytest.mark.parametrize("title", ["", "   "])
def test_create_card_without_a_title_is_skipped(board, title):
    result, skipped = apply_operations(board, [create(title=title)])
    assert result == board
    assert len(skipped) == 1


# --- update_card ----------------------------------------------------------


def test_update_title_only_keeps_details(board):
    result, _ = apply_operations(board, [update("c1", title="New title")])
    assert result.cards["c1"].title == "New title"
    assert result.cards["c1"].details == "first"


def test_update_details_only_keeps_title(board):
    result, _ = apply_operations(board, [update("c1", details="New details")])
    assert result.cards["c1"].title == "One"
    assert result.cards["c1"].details == "New details"


def test_update_both(board):
    result, _ = apply_operations(board, [update("c1", title="T", details="D")])
    assert (result.cards["c1"].title, result.cards["c1"].details) == ("T", "D")


def test_update_can_clear_details(board):
    result, _ = apply_operations(board, [update("c1", details="")])
    assert result.cards["c1"].details == ""


def test_update_does_not_move_the_card(board):
    result, _ = apply_operations(board, [update("c2", title="X")])
    assert card_ids(result, "col-a") == ["c1", "c2"]


def test_update_unknown_card_is_skipped(board):
    result, skipped = apply_operations(board, [update("nope", title="X")])
    assert result == board
    assert skipped == ["card nope not found"]


def test_update_to_a_blank_title_is_skipped(board):
    result, skipped = apply_operations(board, [update("c1", title="  ", details="changed")])
    assert result == board  # the whole operation is skipped, not half applied
    assert len(skipped) == 1


# --- move_card ------------------------------------------------------------


def test_move_to_another_column_at_the_start(board):
    result, skipped = apply_operations(board, [move("c1", "col-b", 0)])
    assert skipped == []
    assert card_ids(result, "col-a") == ["c2"]
    assert card_ids(result, "col-b") == ["c1", "c3"]


def test_move_to_another_column_at_the_end(board):
    result, _ = apply_operations(board, [move("c1", "col-b", 1)])
    assert card_ids(result, "col-b") == ["c3", "c1"]


def test_move_into_an_empty_column(board):
    result, _ = apply_operations(board, [move("c3", "col-c", 0)])
    assert card_ids(result, "col-b") == []
    assert card_ids(result, "col-c") == ["c3"]


def test_move_within_the_same_column(board):
    result, _ = apply_operations(board, [move("c1", "col-a", 1)])
    assert card_ids(result, "col-a") == ["c2", "c1"]


def test_move_within_the_same_column_to_the_start(board):
    result, _ = apply_operations(board, [move("c2", "col-a", 0)])
    assert card_ids(result, "col-a") == ["c2", "c1"]


def test_position_past_the_end_goes_to_the_end(board):
    result, skipped = apply_operations(board, [move("c1", "col-b", 99)])
    assert skipped == []
    assert card_ids(result, "col-b") == ["c3", "c1"]


def test_negative_position_goes_to_the_start(board):
    result, _ = apply_operations(board, [move("c1", "col-b", -5)])
    assert card_ids(result, "col-b") == ["c1", "c3"]


def test_negative_position_within_a_longer_column_still_goes_to_the_start(board):
    # A raw list insert at -1 would put the card before the last one, not first
    result, _ = apply_operations(board, [move("c3", "col-a", -1)])
    assert card_ids(result, "col-a") == ["c3", "c1", "c2"]


def test_move_keeps_the_card_content(board):
    result, _ = apply_operations(board, [move("c1", "col-c", 0)])
    assert result.cards["c1"].model_dump() == board.cards["c1"].model_dump()


def test_move_unknown_card_is_skipped(board):
    result, skipped = apply_operations(board, [move("nope", "col-b", 0)])
    assert result == board
    assert skipped == ["card nope not found"]


def test_move_to_unknown_column_is_skipped_and_the_card_stays_put(board):
    result, skipped = apply_operations(board, [move("c1", "col-missing", 0)])
    assert result == board
    assert skipped == ["column col-missing not found"]


# --- delete_card ----------------------------------------------------------


def test_delete_removes_the_card_everywhere(board):
    result, skipped = apply_operations(board, [delete("c1")])
    assert skipped == []
    assert "c1" not in result.cards
    assert card_ids(result, "col-a") == ["c2"]


def test_delete_the_only_card_in_a_column(board):
    result, _ = apply_operations(board, [delete("c3")])
    assert card_ids(result, "col-b") == []


def test_delete_unknown_card_is_skipped(board):
    result, skipped = apply_operations(board, [delete("nope")])
    assert result == board
    assert skipped == ["card nope not found"]


# --- rename_column --------------------------------------------------------


def test_rename_column(board):
    result, skipped = apply_operations(board, [rename("col-b", "In Progress")])
    assert skipped == []
    assert column(result, "col-b").title == "In Progress"
    assert card_ids(result, "col-b") == ["c3"]


def test_rename_unknown_column_is_skipped(board):
    result, skipped = apply_operations(board, [rename("col-missing", "X")])
    assert result == board
    assert skipped == ["column col-missing not found"]


def test_rename_to_a_blank_title_is_skipped(board):
    result, skipped = apply_operations(board, [rename("col-a", "  ")])
    assert result == board
    assert len(skipped) == 1


# --- several operations ---------------------------------------------------


def test_operations_apply_in_order(board):
    # Both go to the front of col-b, so the later one ends up first
    result, _ = apply_operations(board, [move("c1", "col-b", 0), move("c2", "col-b", 0)])
    assert card_ids(result, "col-b") == ["c2", "c1", "c3"]


def test_a_later_operation_sees_an_earlier_one(board):
    result, skipped = apply_operations(board, [delete("c1"), update("c1", title="Gone")])
    assert "c1" not in result.cards
    assert skipped == ["card c1 not found"]


def test_valid_operations_still_apply_around_a_bad_one(board):
    result, skipped = apply_operations(
        board, [rename("col-a", "Ideas"), delete("nope"), move("c3", "col-c", 0), update("ghost", title="x")]
    )
    assert column(result, "col-a").title == "Ideas"
    assert card_ids(result, "col-c") == ["c3"]
    assert skipped == ["card nope not found", "card ghost not found"]


def test_the_result_is_always_a_consistent_board(board):
    operations = [
        create("col-c", "N1"), move("c1", "col-c", 0), delete("c2"), update("c3", title="T3"),
        move("c3", "col-a", 0), rename("col-b", "B"), delete("missing"), create("col-nope"),
    ]
    result, _ = apply_operations(board, operations)
    # Board validates itself: every card in exactly one column, keys match ids, no duplicates
    Board.model_validate(result.model_dump())
    placed = [card_id for c in result.columns for card_id in c.cardIds]
    assert sorted(placed) == sorted(result.cards)
