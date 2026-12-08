"""Web app (gateway): the page, sign-in, move requests and reports, plus live updates to the browser.

It listens to rr.turns, rr.boards and rr.intersections and pushes them to every open page over Socket.IO.
Run everything with `python launcher.py` (or `docker compose up`); this file alone is only the web part.
"""
import logging
import os
import secrets
import threading
import time

import pika.exceptions
from flask import Flask, jsonify, render_template, request, session
from flask_socketio import SocketIO

import game
from auth import auth_blueprint
from common import BOARDS, INTERSECTIONS, MOVE_REQUESTS, TURNS, connect, load_config, publish_once, setup_logging, subscribe
from report_service import report_blueprint

config = load_config()

app = Flask(__name__)
app.config['RR'] = config
secret = os.environ.get('SECRET_KEY')
if not secret:
    secret = secrets.token_hex(32)
    logging.warning('SECRET_KEY is not set: using a random one, so sign-ins end when the app restarts.')
app.secret_key = secret
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')
app.register_blueprint(auth_blueprint)
app.register_blueprint(report_blueprint)

socketio = SocketIO(app, async_mode='threading')

# The latest board and turn, so a page that opens now gets them straight away.
latest = {'turn': 0, 'board': game.board(config['map_layout'], {})}


@app.get('/')
def home():
    return render_template('index.html')


@app.post('/move')
def move():
    user = session.get('username')
    if not user:
        return jsonify({'error': 'Sign in first.'}), 401
    direction = str((request.get_json(silent=True) or {}).get('direction') or request.args.get('direction', '')).upper()
    if direction not in game.DIRECTIONS:
        return jsonify({'error': 'Direction must be N, S, E or W.'}), 400
    publish_once(config, MOVE_REQUESTS, {'user': user, 'action': 'move', 'direction': direction})
    return jsonify({'queued': direction}), 202


@socketio.on('connect')
def on_connect():
    socketio.emit('turn_update', {'turn': latest['turn']}, to=request.sid)
    socketio.emit('board_update', latest, to=request.sid)


def listen():
    """Forward events from RabbitMQ to the browsers; reconnect if RabbitMQ goes away."""
    def on_turn(msg, _ch):
        latest['turn'] = msg['turn']
        socketio.emit('turn_update', {'turn': msg['turn']})

    def on_board(msg, _ch):
        latest['board'] = msg['board']
        socketio.emit('board_update', {'turn': msg['turn'], 'board': msg['board']})

    def on_intersection(msg, _ch):
        socketio.emit('intersection', msg)

    while True:
        try:
            connection, channel = connect(config)
            # Temporary queues: the browser only needs what happens from now on.
            subscribe(channel, 'web', {TURNS: on_turn, BOARDS: on_board, INTERSECTIONS: on_intersection}, durable=False)
            channel.start_consuming()
        except (pika.exceptions.AMQPError, OSError) as e:
            logging.warning('Live updates lost RabbitMQ (%s); reconnecting in 3 seconds.', e)
            time.sleep(3)


if __name__ == '__main__':
    setup_logging('web')
    threading.Thread(target=listen, daemon=True).start()
    socketio.run(app, host=os.environ.get('HOST', '127.0.0.1'), port=int(os.environ.get('PORT', 8080)),
                 debug=os.environ.get('FLASK_DEBUG') == '1', use_reloader=False, allow_unsafe_werkzeug=True)
