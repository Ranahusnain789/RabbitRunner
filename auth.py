"""Accounts for the web app: register, sign in, sign out. Passwords are stored as salted hashes, never as text."""
import re
import sqlite3

from flask import Blueprint, current_app, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from common import MOVE_REQUESTS, db_path, publish_once

auth_blueprint = Blueprint('auth', __name__)

USERNAME = re.compile(r'^[A-Za-z0-9_-]{2,20}$')


def get_db():
    conn = sqlite3.connect(db_path('users.db'))
    conn.row_factory = sqlite3.Row
    conn.execute('CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password_hash TEXT NOT NULL, '
                 'created_at DATETIME DEFAULT CURRENT_TIMESTAMP)')
    return conn


def _credentials():
    data = request.get_json(silent=True) or {}
    return str(data.get('username', '')).strip(), str(data.get('password', ''))


@auth_blueprint.post('/register')
def register():
    username, password = _credentials()
    if not USERNAME.match(username):
        return jsonify({'error': 'Username: 2 to 20 letters, numbers, - or _.'}), 400
    if len(password) < 8:
        return jsonify({'error': 'Password: at least 8 characters.'}), 400
    db = get_db()
    try:
        db.execute('INSERT INTO users (username, password_hash) VALUES (?, ?)', (username, generate_password_hash(password)))
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify({'error': 'That username is taken.'}), 409
    finally:
        db.close()
    return jsonify({'message': 'Registered. You can sign in now.'}), 201


@auth_blueprint.post('/login')
def login():
    username, password = _credentials()
    db = get_db()
    try:
        row = db.execute('SELECT password_hash FROM users WHERE username = ?', (username,)).fetchone()
    finally:
        db.close()
    if not row or not check_password_hash(row['password_hash'], password):
        return jsonify({'error': 'Wrong username or password.'}), 401
    session.clear()
    session['username'] = username
    # The movement service places the player (their last spot, or a random free cell the first time).
    publish_once(current_app.config['RR'], MOVE_REQUESTS, {'user': username, 'action': 'join'})
    return jsonify({'message': 'Signed in.', 'username': username})


@auth_blueprint.post('/logout')
def logout():
    session.clear()
    return jsonify({'message': 'Signed out.'})


@auth_blueprint.get('/me')
def me():
    return jsonify({'username': session.get('username')})
