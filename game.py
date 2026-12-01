import random

from board import (BOARD_TYPES, DEFAULT_SIZE, DEFAULT_TYPE, INVALID, MAX_SIZE,
                   MIN_SIZE, PEG, create_board)
from recording import GameRecord

# Game modes
MODE_MANUAL = "Manual"
MODE_AUTOMATED = "Automated"
DEFAULT_MODE = MODE_MANUAL

GAME_OVER_MESSAGE = "The game is over. Start a new game to keep playing."


class SolitaireGame:
    # Manual Game
    mode = MODE_MANUAL
    MAX_RANDOMIZE_TRIES = 100

    def __init__(self, board_type=DEFAULT_TYPE, size=DEFAULT_SIZE, rng=None):
        self.board_type = board_type
        self.size = size
        self._rng = rng if rng is not None else random.Random()
        self.board = None
        self._selected = None
        self._move_count = 0
        self._is_over = False
        self._message = ""
        self._recorder = None
        self.new_game()

    # Read-only state. Only the game's own methods may change these.
    @property
    def selected(self):
        return self._selected

    @property
    def move_count(self):
        return self._move_count

    @property
    def is_over(self):
        return self._is_over

    @property
    def message(self):
        return self._message

    # What this kind of game allows. The GUI asks these instead of checking the mode name, so a new mode needs no GUI changes.
    def can_randomize(self):
        return not self._is_over

    def can_step(self):
        return False

    # Board Size
    def set_size(self, value):
        try:
            size = int(value)
            create_board(self.board_type, size)
        except (ValueError, TypeError):
            self._message = (f"Invalid board size. Use an odd number from "
                             f"{MIN_SIZE} to {MAX_SIZE}. Size stays at {self.size}.")
            return False
        self.size = size
        self.new_game()
        return True

    # Board Type
    def is_in_progress(self):
        return self._move_count > 0 and not self._is_over

    def set_board_type(self, board_type):
        if board_type not in BOARD_TYPES:
            self._message = f"Unknown board type: {board_type}"
            return False
        self.board_type = board_type
        self.new_game()
        return True

    # New Game
    def new_game(self):
        self.board = create_board(self.board_type, self.size)
        self._selected = None
        self._move_count = 0
        self._is_over = False
        self._recorder = None
        self._message = (f"New game: {self.board_type} board, size {self.size}, "
                         f"{self.mode} mode.")

    # Recording
    def start_recording(self):
        if self._move_count > 0:
            self._message = "Recording can only start at the beginning of a game."
            return False
        self._recorder = GameRecord(self.board_type, self.size, self.mode)
        return True

    def stop_recording(self):
        record, self._recorder = self._recorder, None
        return record

    def is_recording(self):
        return self._recorder is not None

    # Make Move
    def get_highlighted_destinations(self):
        if self._selected is None:
            return []
        r, c = self._selected
        return [(tr, tc) for (fr, fc, tr, tc) in self.board.get_valid_moves()
                if (fr, fc) == (r, c)]

    def apply_move(self, fr, fc, tr, tc):
        error = self.board.get_move_error(fr, fc, tr, tc)
        if error:
            self._message = f"Invalid move: {error}"
            return False
        self.board.make_move(fr, fc, tr, tc)
        self._selected = None
        self._move_count += 1
        if self._recorder is not None:
            self._recorder.add_move(fr, fc, tr, tc)
        self.check_game_over()
        return True

    def click(self, row, col):
        if self._is_over:
            self._message = GAME_OVER_MESSAGE
            return False

        cell = self.board.get_cell(row, col)

        # Nothing selected yet: select a peg
        if self._selected is None:
            if cell == PEG:
                self._selected = (row, col)
                self._message = "Peg selected. Choose a highlighted hole."
            return False

        # Clicking the same peg again deselects it
        if (row, col) == self._selected:
            self._selected = None
            self._message = "Peg deselected."
            return False

        # Clicking a different peg selects that one instead
        if cell == PEG:
            self._selected = (row, col)
            self._message = "Peg selected. Choose a highlighted hole."
            return False

        # Clicking an empty area off the board deselects
        if cell == INVALID:
            self._selected = None
            self._message = "Peg deselected."
            return False

        # Otherwise try to move into the empty hole
        fr, fc = self._selected
        return self.apply_move(fr, fc, row, col)

    # Randomize
    def randomize(self):
        if self._is_over:
            self._message = GAME_OVER_MESSAGE
            return False

        holes = self.board.holes()
        peg_total = self.board.peg_count()
        pegs = []
        for _ in range(self.MAX_RANDOMIZE_TRIES):
            pegs = self._rng.sample(holes, peg_total)
            self.board.place_pegs(pegs)
            if self.board.get_valid_moves():
                break
        self._selected = None
        if self._recorder is not None:
            self._recorder.add_randomize(pegs)
        self.check_game_over()
        self._message = f"Board randomized. {self._message}"
        return True

    def set_pegs(self, pegs):
        """Put pegs on exactly these positions (used by replay)."""
        self.board.place_pegs(pegs)
        self._selected = None

    # Game Over
    def check_game_over(self):
        pegs = self.board.peg_count()
        if self.board.is_game_over():
            self._is_over = True
            self._message = (f"Game over! Pegs left: {pegs}. "
                             f"Rating: {self.board.get_rating()}.")
        else:
            self._message = f"Pegs left: {pegs}."
        return self._is_over


class AutomatedGame(SolitaireGame):
    # Automatic Game
    mode = MODE_AUTOMATED

    def can_randomize(self):
        return False

    def can_step(self):
        return not self._is_over

    def click(self, row, col):
        if self._is_over:
            self._message = GAME_OVER_MESSAGE
        else:
            self._message = "Automated game: use Step or Autoplay."
        return False

    def randomize(self):
        self._message = "Randomize is only available in a manual game."
        return False

    def step(self):
        if self._is_over:
            self._message = GAME_OVER_MESSAGE
            return False
        moves = self.board.get_valid_moves()
        if not moves:  # should not happen: game would already be over
            self.check_game_over()
            return False
        return self.apply_move(*self._rng.choice(moves))

    def play(self):
        played = 0
        while not self._is_over and self.step():
            played += 1
        return played


GAME_MODES = {
    MODE_MANUAL: SolitaireGame,
    MODE_AUTOMATED: AutomatedGame,
}


def create_game(mode=DEFAULT_MODE, board_type=DEFAULT_TYPE,
                size=DEFAULT_SIZE, rng=None):
    if mode not in GAME_MODES:
        raise ValueError(f"Unknown game mode: {mode}")
    return GAME_MODES[mode](board_type, size, rng)
