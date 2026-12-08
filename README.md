# RabbitRunner

A small real-time multiplayer grid game built as a set of event-driven Python services talking over RabbitMQ.

Players sign in, move around a walled map with the arrow keys, and every turn the server works out who has landed on the same cell. Meetings show up live in the browser, and each player can see their own move history and the people they met.

It is a learning project for message-driven design: every service is a separate process, and they share nothing except messages on RabbitMQ exchanges.

## How it works

```mermaid
flowchart LR
    B[Browser] -- HTTP + Socket.IO --> W[main.py<br/>web app]
    W -- move requests --> MR((rr.move_requests))
    C[global_turn_clock.py] --> T((rr.turns))
    MR --> M[movement_service.py]
    T --> M
    M --> MV((rr.movements))
    MV --> I[intersections_service.py]
    T --> I
    MV --> MB[mapbuilder.py]
    MB --> BD((rr.boards))
    I --> IX((rr.intersections))
    MV --> R[report_service.py]
    IX --> R
    T --> W
    BD --> W
    IX --> W
```

All exchanges are **fanout**, and each service has its own queue on each one, so every service sees every message (no service steals another's messages).

| Exchange | Published by | Message |
|---|---|---|
| `rr.turns` | turn clock | `{"turn": 12, "at": 1700000000}` |
| `rr.move_requests` | web app | `{"action": "join" or "move", "user": "ann", "direction": "N"}` |
| `rr.movements` | movement service | `{"user": "ann", "location": "3,4", "turn": 12, "at": ...}` |
| `rr.boards` | map builder | the grid with each cell's type and players |
| `rr.intersections` | intersections service | `{"users": ["ann", "bob"], "location": "3,4", "turn": 12, "at": ...}` |

| File | Job |
|---|---|
| `game.py` | Pure game rules (free cells, moves, meetings). No I/O, unit-tested. |
| `common.py` | Config, RabbitMQ connection with retry, publish/subscribe helpers. |
| `global_turn_clock.py` | Ticks one turn every `turn_duration` seconds. |
| `movement_service.py` | Validates joins and moves against the map, stores and publishes positions. |
| `intersections_service.py` | Each turn, finds players sharing a cell and reports new meetings. |
| `mapbuilder.py` | Turns positions into a board for the browser. |
| `report_service.py` | Stores history and meetings; serves `/history/<user>` and `/intersections/<user>`. |
| `auth.py` | Register, sign in, sign out (hashed passwords, session cookie). |
| `main.py` | Flask + Socket.IO web app; pushes turns, boards and meetings to the browser. |
| `launcher.py` | Starts every service and restarts any that stop. |

## Run it with Docker

```sh
SECRET_KEY=change-me docker compose up --build
```

Open http://localhost:8080. Register two players in two browsers (or one normal and one private window) and walk them onto the same cell.

The RabbitMQ dashboard is at http://localhost:15672 (user `guest`, password `guest`, local only).

## Run it without Docker

You need Python 3.10+ and a RabbitMQ server.

```sh
docker run -d --name rabbit -p 5672:5672 -p 15672:15672 rabbitmq:3-management-alpine   # or any RabbitMQ
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export SECRET_KEY=change-me                          # Windows PowerShell: $env:SECRET_KEY="change-me"
python launcher.py
```

Settings (environment variables):

| Variable | Default | Meaning |
|---|---|---|
| `RABBITMQ_URL` | value in `config.json` | AMQP URL |
| `SECRET_KEY` | random per start (sessions reset on restart) | Flask session key |
| `HOST` / `PORT` | `127.0.0.1` / `8080` | Web app address |
| `DATA_DIR` | `./data` | Where the SQLite files go |

Edit `map_layout` in `config.json` to change the map: `/` is a wall, `H` is a house (blocked), a space is open ground.

`python reset_db.py` clears all stored players, moves and meetings.

## Tests

```sh
python -m unittest discover -s tests
```

## Ideas for next steps

- Items or goals on the map so meetings mean something
- A leaderboard of who met the most players
- Run each service in its own container to show scaling one service on its own

## Contributing

Issues and pull requests are welcome. Please open an issue first for bigger changes.

## License

MIT, see [LICENSE](LICENSE).
