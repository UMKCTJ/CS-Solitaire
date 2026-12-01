from game import create_game
from recording import MOVE, RecordFormatError, load_record

class Replay:
    def __init__(self, record):
        try:
            self.game = create_game(record.mode, record.board_type, record.size)
        except ValueError as exc:
            raise RecordFormatError(str(exc))
        self.record = record
        self.index = 0
        self.last_event = ""
    @classmethod
    def from_file(cls, path):
        return cls(load_record(path))

    @property
    def total(self):
        return len(self.record.events)

    def is_finished(self):
        return self.index >= self.total

    @property
    def message(self):
        if self.index == 0:
            return (f"Replaying recorded game: {self.record.mode} mode, "
                    f"{self.record.board_type} board, size {self.record.size} "
                    f"({self.total} event{'' if self.total == 1 else 's'}).")
        return (f"Replaying event {self.index} of {self.total}: "
                f"{self.last_event} {self.game.message}")

    def step(self):
        if self.is_finished():
            return False
        kind, data = self.record.events[self.index]
        try:
            if kind == MOVE:
                ok = self.game.apply_move(*data)
                fr, fc, tr, tc = data
                self.last_event = f"move ({fr},{fc}) to ({tr},{tc})."
            else:
                self.game.set_pegs(data)
                self.game.check_game_over()
                ok = True
                self.last_event = "board randomized."
        except ValueError as exc:
            raise RecordFormatError(str(exc))
        if not ok:
            raise RecordFormatError(
                f"Event {self.index + 1} is not a legal move: {self.game.message}")
        self.index += 1
        return True
