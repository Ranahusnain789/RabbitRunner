"""Intersections service: notices when two players stand on the same cell.

Keeps every player's latest position from rr.movements. On each turn from rr.turns it compares positions; a pair that
has just met is saved in data/intersections.db and announced on rr.intersections (once, until they part again).
"""
import logging
import sqlite3
import time

import game
from common import INTERSECTIONS, MOVEMENTS, TURNS, connect, db_path, load_config, publish, run_forever, subscribe


def open_db():
    conn = sqlite3.connect(db_path('intersections.db'))
    conn.execute('''CREATE TABLE IF NOT EXISTS intersections (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user1 TEXT, user2 TEXT, location TEXT, turn INTEGER,
        at DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    return conn


def start():
    config = load_config()
    db = open_db()
    positions = {}
    met = {}  # pairs currently together -> cell, so a pair standing together isn't reported every turn
    connection, channel = connect(config)

    def on_movement(msg, _ch):
        x, y = (int(v) for v in str(msg['location']).split(','))
        positions[str(msg['user'])] = (x, y)

    def on_turn(msg, ch):
        now = game.intersections(positions)
        for (a, b), (x, y) in now.items():
            if met.get((a, b)) == (x, y):
                continue
            db.execute('INSERT INTO intersections (user1, user2, location, turn) VALUES (?, ?, ?, ?)', (a, b, f'{x},{y}', msg['turn']))
            db.commit()
            publish(ch, INTERSECTIONS, {'users': [a, b], 'location': f'{x},{y}', 'turn': msg['turn'], 'at': int(time.time())})
            logging.info('%s and %s met at %s,%s on turn %s', a, b, x, y, msg['turn'])
        met.clear()
        met.update(now)

    # Positions must survive a restart of this service, so its movement queue is durable; turns are only "now".
    subscribe(channel, 'intersections', {MOVEMENTS: on_movement})
    subscribe(channel, 'intersections', {TURNS: on_turn}, durable=False)
    logging.info('Intersections service started.')
    try:
        channel.start_consuming()
    finally:
        db.close()
        if connection.is_open:
            connection.close()


if __name__ == '__main__':
    run_forever('intersections', start)
