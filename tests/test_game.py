import random
import unittest

import game

LAYOUT = [
    ['/', '/', '/', '/'],
    ['/', ' ', 'H', '/'],
    ['/', ' ', ' ', '/'],
    ['/', '/', '/', '/'],
]


class GameRulesTest(unittest.TestCase):
    def test_moves_stop_at_walls_and_houses(self):
        self.assertEqual(game.next_position(LAYOUT, (1, 1), 'S'), (1, 2))
        self.assertIsNone(game.next_position(LAYOUT, (1, 1), 'N'))  # wall
        self.assertIsNone(game.next_position(LAYOUT, (1, 1), 'E'))  # house
        self.assertIsNone(game.next_position(LAYOUT, (1, 1), 'X'))  # not a direction

    def test_players_start_on_a_free_cell(self):
        for seed in range(20):
            x, y = game.random_start(LAYOUT, random.Random(seed))
            self.assertTrue(game.is_free(LAYOUT, x, y))

    def test_intersections_are_pairs_on_the_same_cell(self):
        pairs = game.intersections({'max': (1, 2), 'jon': (1, 2), 'ann': (2, 2), 'bob': (1, 2)})
        self.assertEqual(pairs, {('bob', 'jon'): (1, 2), ('bob', 'max'): (1, 2), ('jon', 'max'): (1, 2)})
        self.assertEqual(game.intersections({'max': (1, 1), 'jon': (1, 2)}), {})

    def test_board_places_players(self):
        board = game.board(LAYOUT, {'max': (1, 2)})
        self.assertEqual(board[2][1]['players'], ['max'])
        self.assertEqual(board[1][2]['type'], 'H')


if __name__ == '__main__':
    unittest.main()
