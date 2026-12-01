import copy
import os
import random
import tempfile
import unittest

from board import EMPTY, INVALID, PEG, create_board
from game import (MODE_AUTOMATED, MODE_MANUAL, AutomatedGame, SolitaireGame, create_game)
from recording import RecordFormatError, load_record, parse_record
from replay import Replay

BOARD_TYPES = ("English", "Hexagon", "Diamond")

def clear_board(board):
    for r in range(board.size):
        for c in range(board.size):
            if board.grid[r][c] != INVALID:
                board.grid[r][c] = EMPTY


def grid_of(game):
    return copy.deepcopy(game.board.grid)

# Choose the game mode (User Story #2)
class TestChooseGameMode(unittest.TestCase):
    def test_manual_mode_creates_manual_game(self):
        game = create_game("Manual", "English", 7)
        self.assertIsInstance(game, SolitaireGame)
        self.assertNotIsInstance(game, AutomatedGame)
        self.assertEqual(game.mode, MODE_MANUAL)

    def test_automated_mode_creates_automated_game(self):
        game = create_game("Automated", "English", 7)
        self.assertIsInstance(game, AutomatedGame)
        self.assertEqual(game.mode, MODE_AUTOMATED)

    def test_default_mode_is_manual(self):
        self.assertEqual(create_game().mode, MODE_MANUAL)

    def test_unknown_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            create_game("Cooperative", "English", 7)

    def test_mode_is_reported_to_the_player(self):
        self.assertIn("Automated", create_game("Automated").message)
        self.assertIn("Manual", create_game("Manual").message)


# Start a new game of chosen size, type and mode (User Story #3)
class TestStartNewGameWithMode(unittest.TestCase):
    def test_new_automated_game_uses_chosen_size_type_and_mode(self):
        game = create_game("Automated", "Hexagon", 9)
        self.assertEqual((game.mode, game.board_type, game.board.size),
                         ("Automated", "Hexagon", 9))
        self.assertEqual(game.move_count, 0)
        self.assertFalse(game.is_over)

    def test_new_game_restores_a_played_automated_board(self):
        game = create_game("Automated", "English", 7, random.Random(1))
        game.step()
        self.assertEqual(game.board.peg_count(), 31)
        game.new_game()
        self.assertEqual(game.board.peg_count(), 32)
        self.assertEqual(game.move_count, 0)
        self.assertFalse(game.is_over)
        self.assertEqual(game.mode, MODE_AUTOMATED)


# Make a move in an automated game (User Story #6)
class TestAutomatedMove(unittest.TestCase):
    def setUp(self):
        self.game = create_game("Automated", "English", 7, random.Random(42))

    def test_step_plays_one_valid_jump(self):
        self.assertTrue(self.game.step())
        self.assertEqual(self.game.board.peg_count(), 31)
        self.assertEqual(self.game.move_count, 1)
        self.assertIn("31", self.game.message)

    def test_step_only_plays_moves_that_were_valid(self):
        for _ in range(5):
            valid = self.game.board.get_valid_moves()
            before = self.game.board.peg_count()
            self.assertTrue(self.game.step())
            self.assertEqual(self.game.board.peg_count(), before - 1)
            self.assertGreater(len(valid), 0)

    def test_same_seed_plays_same_game(self):
        a = create_game("Automated", "English", 7, random.Random(7))
        b = create_game("Automated", "English", 7, random.Random(7))
        a.play()
        b.play()
        self.assertEqual(grid_of(a), grid_of(b))
        self.assertEqual(a.move_count, b.move_count)

    def test_clicking_the_board_does_not_move_in_automated_game(self):
        before = grid_of(self.game)
        self.assertFalse(self.game.click(1, 3))
        self.assertFalse(self.game.click(3, 3))
        self.assertEqual(grid_of(self.game), before)
        self.assertIsNone(self.game.selected)
        self.assertIn("Step or Play", self.game.message)

    def test_diagonal_moves_can_be_played_automatically(self):
        game = create_game("Automated", "Diamond", 9, random.Random(3))
        pegs = game.board.peg_count()
        self.assertTrue(game.step())
        self.assertEqual(game.board.peg_count(), pegs - 1)
        self.assertEqual(game.move_count, 1)


# An automated game is over (User Story #7)
class TestAutomatedGameOver(unittest.TestCase):
    def test_play_runs_until_game_is_over(self):
        game = create_game("Automated", "English", 7, random.Random(5))
        moves = game.play()
        self.assertTrue(game.is_over)
        self.assertEqual(moves, game.move_count)
        self.assertEqual(game.board.get_valid_moves(), [])
        self.assertGreaterEqual(game.board.peg_count(), 1)
        self.assertIn("Game over", game.message)

    def test_every_board_type_finishes(self):
        for board_type in BOARD_TYPES:
            for seed in range(5):
                with self.subTest(board_type=board_type, seed=seed):
                    game = create_game("Automated", board_type, 7,
                                       random.Random(seed))
                    game.play()
                    self.assertTrue(game.is_over)
                    self.assertTrue(game.board.is_game_over())

    def test_game_over_with_one_marble_left(self):
        game = create_game("Automated", "English", 7, random.Random(0))
        clear_board(game.board)
        game.board.grid[3][2] = PEG
        game.board.grid[3][3] = PEG
        self.assertTrue(game.step())              # only move: (3,2) -> (3,4)
        self.assertTrue(game.is_over)
        self.assertEqual(game.board.peg_count(), 1)
        self.assertIn("Outstanding", game.message)

    def test_game_over_when_no_moves_are_possible(self):
        game = create_game("Automated", "English", 7)
        clear_board(game.board)
        game.board.grid[0][2] = PEG
        game.board.grid[6][4] = PEG
        self.assertTrue(game.check_game_over())
        self.assertTrue(game.is_over)

    def test_step_is_rejected_after_game_over(self):
        game = create_game("Automated", "English", 7, random.Random(5))
        game.play()
        before, count = grid_of(game), game.move_count
        self.assertFalse(game.step())
        self.assertEqual(grid_of(game), before)
        self.assertEqual(game.move_count, count)
        self.assertIn("Start a new game", game.message)
        game.new_game()
        self.assertFalse(game.is_over)
        self.assertTrue(game.step())


# Randomize the state of the board during a manual game (User Story #8)
class TestRandomize(unittest.TestCase):
    def setUp(self):
        self.game = SolitaireGame("English", 7, random.Random(11))
        self.game.click(1, 3)
        self.game.click(3, 3)

    def test_peg_count_is_unchanged(self):
        self.assertTrue(self.game.randomize())
        self.assertEqual(self.game.board.peg_count(), 31)

    def test_layout_changes(self):
        before = grid_of(self.game)
        self.game.randomize()
        self.assertNotEqual(grid_of(self.game), before)

    def test_pegs_stay_on_real_holes_only(self):
        invalid_before = {(r, c) for r in range(7) for c in range(7)
                          if self.game.board.grid[r][c] == INVALID}
        self.game.randomize()
        invalid_after = {(r, c) for r in range(7) for c in range(7)
                         if self.game.board.grid[r][c] == INVALID}
        self.assertEqual(invalid_before, invalid_after)

    def test_randomized_board_still_has_a_legal_move(self):
        for seed in range(20):
            with self.subTest(seed=seed):
                game = SolitaireGame("English", 7, random.Random(seed))
                game.randomize()
                self.assertFalse(game.is_over)
                self.assertGreater(len(game.board.get_valid_moves()), 0)

    def test_selection_is_cleared_and_player_is_told(self):
        self.game.click(3, 1)
        self.assertIsNotNone(self.game.selected)
        self.game.randomize()
        self.assertIsNone(self.game.selected)
        self.assertIn("randomized", self.game.message)

    def test_randomize_does_not_count_as_a_move(self):
        self.game.randomize()
        self.assertEqual(self.game.move_count, 1)

    def test_randomize_works_on_every_board_type(self):
        for board_type in BOARD_TYPES:
            with self.subTest(board_type=board_type):
                game = SolitaireGame(board_type, 9, random.Random(2))
                pegs = game.board.peg_count()
                self.assertTrue(game.randomize())
                self.assertEqual(game.board.peg_count(), pegs)

    def test_game_can_continue_after_randomize(self):
        self.game.randomize()
        fr, fc, tr, tc = self.game.board.get_valid_moves()[0]
        self.game.click(fr, fc)
        self.assertTrue(self.game.click(tr, tc))
        self.assertEqual(self.game.board.peg_count(), 30)

    def test_randomize_rejected_in_automated_game(self):
        game = create_game("Automated", "English", 7)
        before = grid_of(game)
        self.assertFalse(game.randomize())
        self.assertEqual(grid_of(game), before)
        self.assertIn("manual", game.message)

    def test_randomize_rejected_after_game_over(self):
        clear_board(self.game.board)
        self.game.board.grid[3][3] = PEG
        self.game.check_game_over()
        before = grid_of(self.game)
        self.assertFalse(self.game.randomize())
        self.assertEqual(grid_of(self.game), before)

# Recording a game and replaying it
class TestRecordingAndReplay(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "game.txt")

    def tearDown(self):
        self.tmp.cleanup()

    def replay_all(self, record):
        replay = Replay(record)
        while replay.step():
            pass
        return replay.game

    def test_not_recording_by_default(self):
        game = SolitaireGame("English", 7)
        self.assertFalse(game.is_recording())
        game.click(1, 3)
        game.click(3, 3)
        self.assertIsNone(game.stop_recording())

    def test_manual_moves_are_recorded_in_order(self):
        game = SolitaireGame("English", 7)
        self.assertTrue(game.start_recording())
        game.click(1, 3)
        game.click(3, 3)
        game.click(2, 1)
        game.click(2, 3)
        record = game.stop_recording()
        self.assertEqual([e[0] for e in record.events], ["MOVE", "MOVE"])
        self.assertEqual(record.events[0][1], (1, 3, 3, 3))
        self.assertEqual(record.events[1][1], (2, 1, 2, 3))

    def test_rejected_moves_are_not_recorded(self):
        game = SolitaireGame("English", 7)
        game.start_recording()
        game.click(0, 3)
        game.click(3, 3)                           # three holes away: rejected
        self.assertEqual(game.stop_recording().events, [])

    def test_recording_cannot_start_mid_game(self):
        game = SolitaireGame("English", 7)
        game.click(1, 3)
        game.click(3, 3)
        self.assertFalse(game.start_recording())
        self.assertFalse(game.is_recording())
        self.assertIn("beginning", game.message)

    def test_new_game_discards_the_recording(self):
        game = SolitaireGame("English", 7)
        game.start_recording()
        game.new_game()
        self.assertFalse(game.is_recording())

    def test_record_text_has_header_and_one_line_per_event(self):
        game = SolitaireGame("Hexagon", 9)
        game.start_recording()
        text = game.stop_recording().to_text()
        lines = text.splitlines()
        self.assertEqual(lines[0], "Peg Solitaire Record")
        self.assertIn("Board: Hexagon", lines)
        self.assertIn("Size: 9", lines)
        self.assertIn("Mode: Manual", lines)
        self.assertEqual(lines[-1], "Moves:")

    def test_save_and_load_round_trip(self):
        game = create_game("Automated", "Diamond", 9, random.Random(4))
        game.start_recording()
        game.play()
        record = game.stop_recording()
        record.save(self.path)
        loaded = load_record(self.path)
        self.assertEqual((loaded.board_type, loaded.size, loaded.mode),
                         ("Diamond", 9, "Automated"))
        self.assertEqual(loaded.events, record.events)

    def test_replay_reproduces_a_finished_automated_game(self):
        for board_type in BOARD_TYPES:
            with self.subTest(board_type=board_type):
                game = create_game("Automated", board_type, 7, random.Random(9))
                game.start_recording()
                game.play()
                record = game.stop_recording()
                replayed = self.replay_all(record)
                self.assertEqual(grid_of(replayed), grid_of(game))
                self.assertTrue(replayed.is_over)
                self.assertEqual(replayed.move_count, game.move_count)

    def test_replay_reproduces_a_manual_game_with_randomize(self):
        game = SolitaireGame("English", 7, random.Random(8))
        game.start_recording()
        game.click(1, 3)
        game.click(3, 3)
        game.randomize()
        while not game.is_over:                    # finish the game by hand
            fr, fc, tr, tc = game.board.get_valid_moves()[0]
            game.click(fr, fc)
            game.click(tr, tc)
        record = game.stop_recording()
        record.save(self.path)

        replayed = self.replay_all(load_record(self.path))
        self.assertEqual(grid_of(replayed), grid_of(game))
        self.assertTrue(replayed.is_over)
        self.assertEqual(replayed.mode, MODE_MANUAL)

    def test_replay_steps_one_event_at_a_time(self):
        game = SolitaireGame("English", 7)
        game.start_recording()
        game.click(1, 3)
        game.click(3, 3)
        replay = Replay(game.stop_recording())
        self.assertEqual(replay.total, 1)
        self.assertFalse(replay.is_finished())
        self.assertEqual(replay.game.board.peg_count(), 32)
        self.assertTrue(replay.step())
        self.assertEqual(replay.game.board.peg_count(), 31)
        self.assertTrue(replay.is_finished())
        self.assertFalse(replay.step())

    def test_replay_game_does_not_record_itself(self):
        game = SolitaireGame("English", 7)
        game.start_recording()
        game.click(1, 3)
        game.click(3, 3)
        replay = Replay(game.stop_recording())
        replay.step()
        self.assertFalse(replay.game.is_recording())

    def test_bad_files_are_rejected_with_a_clear_error(self):
        bad_texts = [
            "",
            "testing 123",
            "Peg Solitaire Record\nBoard: English\nSize: seven\nMode: Manual\nMoves:\n",
            "Peg Solitaire Record\nBoard: English\nSize: 7\nMode: Manual\n",
            "Peg Solitaire Record\nBoard: English\nSize: 7\nMode: Manual\nMoves:\nJUMP 1,3 3,3\n",
            "Peg Solitaire Record\nBoard: English\nSize: 7\nMode: Manual\nMoves:\nMOVE 1,3\n",
        ]
        for text in bad_texts:
            with self.subTest(text=text):
                with self.assertRaises(RecordFormatError):
                    parse_record(text)

    def test_replay_of_an_illegal_move_stops_with_an_error(self):
        record = parse_record(
            "Peg Solitaire Record\nBoard: English\nSize: 7\nMode: Manual\n"
            "Moves:\nMOVE 0,3 3,3\n")
        with self.assertRaises(RecordFormatError):
            Replay(record).step()

    def test_replay_of_an_unknown_board_or_mode_is_an_error(self):
        for header in ("Board: Triangle\nSize: 7\nMode: Manual",
                       "Board: English\nSize: 7\nMode: Cooperative"):
            with self.subTest(header=header):
                record = parse_record(
                    "Peg Solitaire Record\n" + header + "\nMoves:\n")
                with self.assertRaises(RecordFormatError):
                    Replay(record)

# Design changes: encapsulation and capability checks
class TestDesignChanges(unittest.TestCase):
    def test_board_lists_its_holes(self):
        board = create_board("English", 7)
        holes = board.holes()
        self.assertEqual(len(holes), 33)
        self.assertNotIn((0, 0), holes)
        self.assertIn((3, 3), holes)

    def test_place_pegs_puts_pegs_only_where_asked(self):
        board = create_board("English", 7)
        board.place_pegs([(3, 2), (3, 3)])
        self.assertEqual(board.peg_count(), 2)
        self.assertEqual(board.get_cell(3, 2), PEG)
        self.assertEqual(board.get_cell(1, 3), EMPTY)

    def test_place_pegs_off_board_leaves_board_unchanged(self):
        board = create_board("English", 7)
        before = copy.deepcopy(board.grid)
        with self.assertRaises(ValueError):
            board.place_pegs([(3, 3), (0, 0)])
        self.assertEqual(board.grid, before)

    def test_game_state_is_read_only_from_outside(self):
        game = SolitaireGame("English", 7)
        for name in ("is_over", "move_count", "selected", "message"):
            with self.subTest(attribute=name):
                with self.assertRaises(AttributeError):
                    setattr(game, name, None)

    def test_manual_game_capabilities(self):
        game = SolitaireGame("English", 7)
        self.assertTrue(game.can_randomize())
        self.assertFalse(game.can_step())
        clear_board(game.board)
        game.check_game_over()
        self.assertFalse(game.can_randomize())

    def test_automated_game_capabilities(self):
        game = create_game("Automated", "English", 7, random.Random(1))
        self.assertFalse(game.can_randomize())
        self.assertTrue(game.can_step())
        game.play()
        self.assertFalse(game.can_step())

    def test_automated_game_overrides_randomize(self):
        self.assertIsNot(AutomatedGame.randomize, SolitaireGame.randomize)

    def test_replay_status_does_not_change_game_message(self):
        game = SolitaireGame("English", 7)
        game.start_recording()
        game.click(1, 3)
        game.click(3, 3)
        game.click(2, 1)
        game.click(2, 3)
        replay = Replay(game.stop_recording())
        replay.step()
        self.assertEqual(replay.game.message, "Pegs left: 31.")
        self.assertIn("event 1 of 2", replay.message)

if __name__ == "__main__":
    unittest.main()
