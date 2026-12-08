"""Deletes every local database (accounts, movements, meetings, reports) so the game starts fresh.

Stop the services first. RabbitMQ queues are not touched; purge them from the RabbitMQ management page if needed.
"""
import glob
import os

from common import DATA_DIR


def main():
    removed = [path for path in glob.glob(os.path.join(DATA_DIR, '*.db'))]
    for path in removed:
        os.remove(path)
    print(f'Removed {len(removed)} database file(s) from {DATA_DIR}.' if removed else 'Nothing to remove.')


if __name__ == '__main__':
    main()
