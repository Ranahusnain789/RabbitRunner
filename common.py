"""Shared setup for every service: configuration, logging and RabbitMQ messaging.

Events go through fanout exchanges, so every service that subscribes gets its own copy of each message:

    rr.turns          the clock ticked          {"turn": 12, "at": 1733700000}
    rr.move_requests  a player asked to move    {"user": "max", "action": "join" | "move", "direction": "N"}
    rr.movements      a player's position       {"user": "max", "location": "3,4", "turn": 12, "at": ...}
    rr.boards         the whole board           {"turn": 12, "board": [[{"type": " ", "players": []}, ...]]}
    rr.intersections  two players met           {"users": ["jon", "max"], "location": "3,4", "turn": 12, "at": ...}
"""
import json
import logging
import os
import time

import pika
import pika.exceptions

TURNS = 'rr.turns'
MOVE_REQUESTS = 'rr.move_requests'
MOVEMENTS = 'rr.movements'
BOARDS = 'rr.boards'
INTERSECTIONS = 'rr.intersections'
EXCHANGES = (TURNS, MOVE_REQUESTS, MOVEMENTS, BOARDS, INTERSECTIONS)

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get('DATA_DIR', os.path.join(HERE, 'data'))


def load_config():
    with open(os.path.join(HERE, 'config.json'), encoding='utf-8') as f:
        config = json.load(f)
    # The environment wins, so Docker and local runs need no file edits.
    config['rabbitmq_url'] = os.environ.get('RABBITMQ_URL') or config.get('rabbitmq_url') or 'amqp://guest:guest@localhost:5672/'
    return config


def setup_logging(name):
    logging.basicConfig(level=os.environ.get('LOG_LEVEL', 'INFO'), format=f'%(asctime)s {name:<13} %(levelname)s %(message)s')
    logging.getLogger('pika').setLevel(logging.WARNING)


def db_path(filename):
    os.makedirs(DATA_DIR, exist_ok=True)
    return os.path.join(DATA_DIR, filename)


def connect(config, attempts=30):
    """A connection with every exchange declared. Retries while RabbitMQ is still starting."""
    params = pika.URLParameters(config['rabbitmq_url'])
    for attempt in range(1, attempts + 1):
        try:
            connection = pika.BlockingConnection(params)
            channel = connection.channel()
            for exchange in EXCHANGES:
                channel.exchange_declare(exchange=exchange, exchange_type='fanout', durable=True)
            return connection, channel
        except pika.exceptions.AMQPConnectionError:
            logging.warning('RabbitMQ not reachable yet (attempt %s/%s), retrying...', attempt, attempts)
            time.sleep(2)
    raise SystemExit('Could not connect to RabbitMQ at ' + config['rabbitmq_url'])


def publish(channel, exchange, payload):
    channel.basic_publish(exchange=exchange, routing_key='', body=json.dumps(payload),
                          properties=pika.BasicProperties(delivery_mode=2, content_type='application/json'))


def publish_once(config, exchange, payload):
    """Publish from code without its own long-lived connection (e.g. a web request): open, send, close."""
    connection, channel = connect(config, attempts=3)
    try:
        publish(channel, exchange, payload)
    finally:
        connection.close()


def subscribe(channel, service, handlers, durable=True):
    """Give `service` its own queue on each exchange and call handlers[exchange](payload, channel) per message.

    durable=True keeps messages while the service is down (recorders); False gives a temporary queue (live views).
    A message that can't be read or handled is logged and dropped, so one bad message never blocks the queue.
    """
    channel.basic_qos(prefetch_count=50)
    for exchange, handler in handlers.items():
        queue = f'{service}.{exchange}' if durable else ''
        result = channel.queue_declare(queue=queue, durable=durable, exclusive=not durable, auto_delete=not durable)
        name = result.method.queue
        channel.queue_bind(queue=name, exchange=exchange)

        def on_message(ch, method, _properties, body, handler=handler, exchange=exchange):
            try:
                handler(json.loads(body), ch)
            except (ValueError, KeyError, TypeError) as e:
                logging.error('Skipped a bad message on %s: %s', exchange, e)
            except Exception:
                logging.exception('Error handling a message on %s', exchange)
            ch.basic_ack(delivery_tag=method.delivery_tag)

        channel.basic_consume(queue=name, on_message_callback=on_message, auto_ack=False)


def run_forever(name, start):
    """Run start() (which connects and consumes); reconnect if RabbitMQ drops the connection."""
    setup_logging(name)
    while True:
        try:
            start()
        except KeyboardInterrupt:
            logging.info('Stopped.')
            return
        except (pika.exceptions.AMQPConnectionError, pika.exceptions.ChannelClosedByBroker,
                pika.exceptions.StreamLostError) as e:
            logging.warning('Lost RabbitMQ (%s). Reconnecting in 3 seconds...', e)
            time.sleep(3)
