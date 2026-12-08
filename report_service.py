"""Report service: records every movement and intersection in data/reports.db for the Reports tab.

Run as a service it consumes rr.movements and rr.intersections. The web app imports `report_blueprint` to read the
reports (only the signed-in player's own).
"""
import logging
import sqlite3

from flask import Blueprint, jsonify, session

from common import INTERSECTIONS, MOVEMENTS, connect, db_path, load_config, run_forever, subscribe

report_blueprint = Blueprint('report', __name__)


def open_db():
    conn = sqlite3.connect(db_path('reports.db'))
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS movements (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user TEXT, location TEXT, turn INTEGER, at INTEGER);
        CREATE TABLE IF NOT EXISTS intersections (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user1 TEXT, user2 TEXT, location TEXT, turn INTEGER, at INTEGER);
        CREATE INDEX IF NOT EXISTS movements_user ON movements (user);
    ''')
    return conn


def _signed_in_as(user):
    return session.get('username') == user


@report_blueprint.route('/history/<user>')
def movement_history(user):
    if not _signed_in_as(user):
        return jsonify({'error': 'Sign in as this player to see their history.'}), 403
    db = open_db()
    try:
        rows = db.execute('SELECT location, turn, at FROM movements WHERE user = ? ORDER BY id DESC LIMIT 200', (user,)).fetchall()
    finally:
        db.close()
    return jsonify({'movements': [{'location': loc, 'turn': turn, 'at': at} for loc, turn, at in rows]})


@report_blueprint.route('/intersections/<user>')
def intersection_history(user):
    if not _signed_in_as(user):
        return jsonify({'error': 'Sign in as this player to see their intersections.'}), 403
    db = open_db()
    try:
        rows = db.execute('SELECT user1, user2, location, turn, at FROM intersections WHERE user1 = ? OR user2 = ? '
                          'ORDER BY id DESC LIMIT 200', (user, user)).fetchall()
    finally:
        db.close()
    return jsonify({'intersections': [{'with': u2 if u1 == user else u1, 'location': loc, 'turn': turn, 'at': at}
                                      for u1, u2, loc, turn, at in rows]})


def start():
    config = load_config()
    db = open_db()
    connection, channel = connect(config)

    def on_movement(msg, _ch):
        db.execute('INSERT INTO movements (user, location, turn, at) VALUES (?, ?, ?, ?)',
                   (str(msg['user']), str(msg['location']), msg.get('turn'), msg.get('at')))
        db.commit()

    def on_intersection(msg, _ch):
        a, b = msg['users']
        db.execute('INSERT INTO intersections (user1, user2, location, turn, at) VALUES (?, ?, ?, ?, ?)',
                   (a, b, str(msg['location']), msg.get('turn'), msg.get('at')))
        db.commit()

    subscribe(channel, 'report', {MOVEMENTS: on_movement, INTERSECTIONS: on_intersection})
    logging.info('Report service started.')
    try:
        channel.start_consuming()
    finally:
        db.close()
        if connection.is_open:
            connection.close()


if __name__ == '__main__':
    run_forever('report', start)
