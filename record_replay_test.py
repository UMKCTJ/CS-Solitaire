import copy
import os
import random
import tempfile
import unittest

from game import MODE_AUTOMATED, MODE_MANUAL, SolitaireGame, create_game
from recording import MOVE, RANDOMIZE, load_record
from replay import Replay

BOARD_TYPES = ("English", "Hexagon", "Diamond")

def play_manual_game(game, randomize_after=()):
    while not game.is_over:
        fr, fc, tr, tc = game.board.get_valid_moves()[0]
        game.click(fr, fc)
        game.click(tr, tc)
        if game.move_count in randomize_after and not game.is_over:
            game.randomize()

def replay_file(path):
    replay = Replay.from_file(path)
    while replay.step():
        pass
    return replay

def snapshot(game):
    return copy.deepcopy(game.board.grid)

class RecordReplayTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "game.txt")

    def tearDown(self):
        self.tmp.cleanup()

    def record_to_file(self, game, play):
        self.assertTrue(game.start_recording())
        play(game)
        self.assertTrue(game.is_over)
        game.stop_recording().save(self.path)
        return load_record(self.path)

    def count(self, record, kind):
        return sum(1 for k, _ in record.events if k == kind)

    def assert_replay_matches(self, game):
        replay = replay_file(self.path)
        self.assertTrue(replay.is_finished())
        self.assertTrue(replay.game.is_over)
        self.assertEqual(snapshot(replay.game), snapshot(game))
        self.assertEqual(replay.game.move_count, game.move_count)
        self.assertEqual(replay.game.board.peg_count(), game.board.peg_count())
        self.assertEqual(replay.game.mode, game.mode)
        self.assertEqual(replay.game.message, game.message)   # same rating
        return replay

# Features 1 and 2: manual game without randomize
class TestManualGameWithoutRandomize(RecordReplayTestCase):
    def test_complete_manual_game_is_recorded(self):
        game = SolitaireGame("English", 7)
        record = self.record_to_file(game, play_manual_game)

        self.assertEqual((record.board_type, record.size, record.mode),
                         ("English", 7, MODE_MANUAL))
        self.assertEqual(self.count(record, MOVE), game.move_count)
        self.assertEqual(self.count(record, RANDOMIZE), 0)
        with open(self.path, encoding="utf-8") as f:
            lines = f.read().splitlines()
        self.assertEqual(lines[0], "Peg Solitaire Record")
        self.assertEqual(len(lines), 5 + game.move_count)  # header + one per move

    def test_complete_manual_game_is_replayed(self):
        game = SolitaireGame("English", 7)
        self.record_to_file(game, play_manual_game)
        self.assert_replay_matches(game)

    def test_every_board_type_records_and_replays(self):
        for board_type in BOARD_TYPES:
            with self.subTest(board_type=board_type):
                game = SolitaireGame(board_type, 9)
                self.record_to_file(game, play_manual_game)
                self.assert_replay_matches(game)


# Features 3 and 4: manual game that sporadically uses randomize
class TestManualGameWithRandomize(RecordReplayTestCase):
    RANDOMIZE_AFTER = (3, 8, 12)

    def play(self, game):
        play_manual_game(game, randomize_after=self.RANDOMIZE_AFTER)

    def test_complete_manual_game_with_randomize_is_recorded(self):
        game = SolitaireGame("English", 7, random.Random(21))
        record = self.record_to_file(game, self.play)

        self.assertEqual(self.count(record, MOVE), game.move_count)
        self.assertGreaterEqual(self.count(record, RANDOMIZE), 2)
        # Randomize events sit between moves, in the order they happened
        kinds = [k for k, _ in record.events]
        self.assertEqual(kinds[:3], [MOVE, MOVE, MOVE])
        self.assertEqual(kinds[3], RANDOMIZE)
        # Each randomize event stores the pegs left at that moment
        moves_so_far = 0
        start_pegs = SolitaireGame("English", 7).board.peg_count()
        for kind, data in record.events:
            if kind == MOVE:
                moves_so_far += 1
            else:
                self.assertEqual(len(data), start_pegs - moves_so_far)

    def test_complete_manual_game_with_randomize_is_replayed(self):
        game = SolitaireGame("English", 7, random.Random(21))
        self.record_to_file(game, self.play)
        self.assert_replay_matches(game)

    def test_replay_does_not_reshuffle(self):
        """Replay uses the saved layout, not a new random one."""
        for seed in range(5):
            with self.subTest(seed=seed):
                game = SolitaireGame("Hexagon", 9, random.Random(seed))
                self.record_to_file(game, self.play)
                self.assert_replay_matches(game)


# Features 5 and 6: automated game
class TestAutomatedGame(RecordReplayTestCase):
    def test_complete_automated_game_is_recorded(self):
        game = create_game(MODE_AUTOMATED, "English", 7, random.Random(3))
        record = self.record_to_file(game, lambda g: g.play())

        self.assertEqual(record.mode, MODE_AUTOMATED)
        self.assertEqual(self.count(record, MOVE), game.move_count)
        self.assertEqual(self.count(record, RANDOMIZE), 0)

    def test_complete_automated_game_is_replayed(self):
        game = create_game(MODE_AUTOMATED, "English", 7, random.Random(3))
        self.record_to_file(game, lambda g: g.play())
        replay = self.assert_replay_matches(game)
        self.assertEqual(replay.game.mode, MODE_AUTOMATED)

    def test_every_board_type_records_and_replays(self):
        for board_type in BOARD_TYPES:
            with self.subTest(board_type=board_type):
                game = create_game(MODE_AUTOMATED, board_type, 7,
                                   random.Random(17))
                self.record_to_file(game, lambda g: g.play())
                self.assert_replay_matches(game)


# What the player sees while a replay runs
class TestReplayStatus(RecordReplayTestCase):
    def test_status_names_the_game_before_the_first_event(self):
        game = SolitaireGame("Diamond", 9)
        self.record_to_file(game, play_manual_game)
        replay = Replay.from_file(self.path)
        self.assertIn("Manual mode", replay.message)
        self.assertIn("Diamond", replay.message)
        self.assertIn(f"{replay.total} events", replay.message)

    def test_status_describes_each_move(self):
        game = SolitaireGame("English", 7)
        self.record_to_file(game, play_manual_game)
        replay = Replay.from_file(self.path)
        replay.step()
        fr, fc, tr, tc = replay.record.events[0][1]
        self.assertIn(f"event 1 of {replay.total}", replay.message)
        self.assertIn(f"move ({fr},{fc}) to ({tr},{tc})", replay.message)
        self.assertIn("Pegs left", replay.message)

    def test_status_reports_a_randomize_event(self):
        game = SolitaireGame("English", 7, random.Random(21))
        self.record_to_file(
            game, lambda g: play_manual_game(g, randomize_after=(1,)))
        replay = Replay.from_file(self.path)
        replay.step()
        replay.step()
        self.assertIn("board randomized", replay.message)

    def test_status_shows_result_at_the_end(self):
        game = create_game(MODE_AUTOMATED, "English", 7, random.Random(3))
        self.record_to_file(game, lambda g: g.play())
        replay = replay_file(self.path)
        self.assertIn("Game over", replay.message)
        self.assertIn("Rating", replay.message)

if __name__ == "__main__":
    unittest.main()
