"""Map builder: keeps the board (map + every player on it) and publishes it on rr.boards whenever a player moves."""
import logging

import game
from common import BOARDS, MOVEMENTS, TURNS, connect, load_config, publish, run_forever, subscribe


def start():
    config = load_config()
    layout = config['map_layout']
    positions = {}
    turn = {'now': 0}
    connection, channel = connect(config)

    def on_turn(msg, _ch):
        turn['now'] = int(msg['turn'])

    def on_movement(msg, ch):
        x, y = (int(v) for v in str(msg['location']).split(','))
        positions[str(msg['user'])] = (x, y)
        publish(ch, BOARDS, {'turn': turn['now'], 'board': game.board(layout, positions)})

    subscribe(channel, 'mapbuilder', {MOVEMENTS: on_movement})
    subscribe(channel, 'mapbuilder', {TURNS: on_turn}, durable=False)
    # An empty board straight away, so a browser that opens before anyone moves still sees the map.
    publish(channel, BOARDS, {'turn': 0, 'board': game.board(layout, positions)})
    logging.info('Map builder started.')
    try:
        channel.start_consuming()
    finally:
        if connection.is_open:
            connection.close()


if __name__ == '__main__':
    run_forever('mapbuilder', start)
