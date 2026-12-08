"""Global turn clock: broadcasts the next turn number every `turn_duration` seconds on rr.turns."""
import logging
import time

from common import TURNS, connect, load_config, publish, run_forever

state = {'turn': 0}


def start():
    config = load_config()
    duration = float(config.get('turn_duration', 1))
    connection, channel = connect(config)
    logging.info('Turn clock started: one turn every %ss.', duration)
    try:
        while True:
            state['turn'] += 1
            publish(channel, TURNS, {'turn': state['turn'], 'at': int(time.time())})
            logging.debug('Turn %s', state['turn'])
            # Sleeping through the connection keeps its heartbeats answered.
            connection.sleep(duration)
    finally:
        if connection.is_open:
            connection.close()


if __name__ == '__main__':
    run_forever('turn-clock', start)
