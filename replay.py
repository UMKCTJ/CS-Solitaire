from logic import create_game
from recording import MOVE, RecordFormatError, load_record

class Replay:
    def __init__(self, record):
        try:
            self.game = create_game(record.mode, record.board_type, record.size)
        except ValueError as exc:
            raise RecordFormatError(str(exc))
        self.record = record
        self.index = 0

    @classmethod
    def from_file(cls, path):
        return cls(load_record(path))

    @property
    def total(self):
        return len(self.record.events)

    def is_finished(self):
        return self.index >= self.total

    # Apply next event
    def step(self):
        if self.is_finished():
            return False
        kind, data = self.record.events[self.index]
        try:
            if kind == MOVE:
                ok = self.game.apply_move(*data)
            else:
                self.game.set_pegs(data)
                self.game.check_game_over()
                ok = True
        except ValueError as exc:
            raise RecordFormatError(str(exc))
        if not ok:
            raise RecordFormatError(
                f"Event {self.index + 1} is not a legal move: {self.game.message}")
        self.index += 1
        if not self.game.is_over:
            self.game.message = f"Replaying: event {self.index} of {self.total}."
        return True
