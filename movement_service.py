"""Movement service: owns where every player is.

Listens to rr.move_requests (join or move), checks each move against the map, saves the position and history in
data/movements.db and announces the result on rr.movements, stamped with the current turn from rr.turns.
"""
import logging
import sqlite3
import time

import game
from common import MOVE_REQUESTS, MOVEMENTS, TURNS, connect, db_path, load_config, publish, run_forever, subscribe


def open_db():
    conn = sqlite3.connect(db_path('movements.db'))
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS user_positions (user TEXT PRIMARY KEY, x INTEGER, y INTEGER);
        CREATE TABLE IF NOT EXISTS movement_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user TEXT, x INTEGER, y INTEGER, turn INTEGER,
            at DATETIME DEFAULT CURRENT_TIMESTAMP);
    ''')
    return conn


def start():
    config = load_config()
    layout = config['map_layout']
    db = open_db()
    turn = {'now': 0}
    connection, channel = connect(config)

    def position_of(user):
        row = db.execute('SELECT x, y FROM user_positions WHERE user = ?', (user,)).fetchone()
        return tuple(row) if row else None

    def announce(ch, user, x, y):
        db.execute('INSERT INTO movement_history (user, x, y, turn) VALUES (?, ?, ?, ?)', (user, x, y, turn['now']))
        db.commit()
        publish(ch, MOVEMENTS, {'user': user, 'location': f'{x},{y}', 'turn': turn['now'], 'at': int(time.time())})

    def on_turn(msg, _ch):
        turn['now'] = int(msg['turn'])

    def on_request(msg, ch):
        user = str(msg['user'])
        current = position_of(user)
        if msg.get('action') == 'join' or current is None:
            # A player who joins keeps their last position; a new player starts on a random free cell.
            if current is None or not game.is_free(layout, *current):
                current = game.random_start(layout)
                db.execute('INSERT OR REPLACE INTO user_positions (user, x, y) VALUES (?, ?, ?)', (user, *current))
            announce(ch, user, *current)
            logging.info('%s joined at %s', user, current)
            if msg.get('action') == 'join':
                return
        target = game.next_position(layout, current, msg.get('direction'))
        if target is None:
            logging.info('%s blocked moving %s from %s', user, msg.get('direction'), current)
            return
        db.execute('UPDATE user_positions SET x = ?, y = ? WHERE user = ?', (*target, user))
        announce(ch, user, *target)

    subscribe(channel, 'movement', {TURNS: on_turn}, durable=False)
    subscribe(channel, 'movement', {MOVE_REQUESTS: on_request})
    logging.info('Movement service started.')
    try:
        channel.start_consuming()
    finally:
        db.close()
        if connection.is_open:
            connection.close()


if __name__ == '__main__':
    run_forever('movement', start)
