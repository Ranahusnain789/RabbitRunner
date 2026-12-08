"""Starts every service and the web app, restarts any that stops, and stops them all on Ctrl+C.

Each service writes its log straight to this terminal (nothing is captured, so no service can block on a full pipe).
"""
import signal
import subprocess
import sys
import time

SERVICES = {
    'turn-clock': 'global_turn_clock.py',
    'movement': 'movement_service.py',
    'intersections': 'intersections_service.py',
    'mapbuilder': 'mapbuilder.py',
    'report': 'report_service.py',
    'web': 'main.py',
}


def start(name):
    print(f'Starting {name}...', flush=True)
    return subprocess.Popen([sys.executable, SERVICES[name]])


def main():
    processes = {name: start(name) for name in SERVICES}
    try:
        while True:
            time.sleep(2)
            for name, proc in list(processes.items()):
                code = proc.poll()
                if code is not None:
                    print(f'{name} stopped (exit code {code}); restarting in 3 seconds.', flush=True)
                    time.sleep(3)
                    processes[name] = start(name)
    except KeyboardInterrupt:
        print('Stopping all services...', flush=True)
        for proc in processes.values():
            if proc.poll() is None:
                # Windows has no SIGINT for a single child process; terminate() is the clean equivalent there.
                proc.terminate() if sys.platform == 'win32' else proc.send_signal(signal.SIGINT)
        deadline = time.time() + 10
        for proc in processes.values():
            try:
                proc.wait(timeout=max(0.1, deadline - time.time()))
            except subprocess.TimeoutExpired:
                proc.kill()
        print('All services stopped.')


if __name__ == '__main__':
    main()
