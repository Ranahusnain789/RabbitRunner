"""Pure game rules: the map, moves and intersections. No RabbitMQ or database here, so it is easy to test."""
import random
from itertools import combinations

WALL = '/'
HOUSE = 'H'
FREE = ' '

DIRECTIONS = {'N': (0, -1), 'S': (0, 1), 'E': (1, 0), 'W': (-1, 0)}


def is_free(layout, x, y):
    """True when (x, y) is on the map and not a wall or a house."""
    return 0 <= y < len(layout) and 0 <= x < len(layout[y]) and layout[y][x] == FREE


def free_cells(layout):
    return [(x, y) for y, row in enumerate(layout) for x, cell in enumerate(row) if cell == FREE]


def random_start(layout, rng=random):
    cells = free_cells(layout)
    if not cells:
        raise ValueError('The map has no free cell to start on.')
    return rng.choice(cells)


def next_position(layout, position, direction):
    """Where a move in `direction` leads, or None when it is blocked or the direction is unknown."""
    if direction not in DIRECTIONS:
        return None
    dx, dy = DIRECTIONS[direction]
    x, y = position[0] + dx, position[1] + dy
    return (x, y) if is_free(layout, x, y) else None


def intersections(positions):
    """Pairs of players on the same cell: {(user_a, user_b): (x, y)} with user_a < user_b."""
    by_cell = {}
    for user, cell in positions.items():
        by_cell.setdefault(tuple(cell), []).append(user)
    pairs = {}
    for cell, users in by_cell.items():
        for a, b in combinations(sorted(users), 2):
            pairs[(a, b)] = cell
    return pairs


def board(layout, positions):
    """The map with players on it: a cell holds a list of the usernames standing there."""
    cells = [[{'type': cell, 'players': []} for cell in row] for row in layout]
    for user, (x, y) in sorted(positions.items()):
        if 0 <= y < len(cells) and 0 <= x < len(cells[y]):
            cells[y][x]['players'].append(user)
    return cells
