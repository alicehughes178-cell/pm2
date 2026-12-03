from pydantic import BaseModel, Field, model_validator


class Card(BaseModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    details: str


class Column(BaseModel):
    id: str = Field(min_length=1)
    title: str  # may be empty: the UI lets a title be cleared while typing
    cardIds: list[str]


class Board(BaseModel):
    columns: list[Column]
    cards: dict[str, Card]

    @model_validator(mode="after")
    def check_consistency(self):
        column_ids = [column.id for column in self.columns]
        if len(set(column_ids)) != len(column_ids):
            raise ValueError("duplicate column id")
        placed = [card_id for column in self.columns for card_id in column.cardIds]
        if len(set(placed)) != len(placed):
            raise ValueError("a card is listed in more than one place")
        if set(placed) != set(self.cards):
            raise ValueError("cards and the columns' cardIds do not match")
        if any(key != card.id for key, card in self.cards.items()):
            raise ValueError("a card's key does not match its id")
        if set(column_ids) & set(self.cards):
            raise ValueError("a column and a card share an id")
        return self
