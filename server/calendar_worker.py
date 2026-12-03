"""Calendar sync service; embedded in local-demo API or run separately."""
import logging
import signal
import threading
import time
import uuid
from server.google_calendar import GoogleError


class CalendarWorker:
    def __init__(self, app, interval=60):
        self.app = app
        self.interval = interval
        self.owner = str(uuid.uuid4())
        self.stop = threading.Event()
        self.thread = None

    def heartbeat(self):
        with self.app.store.connect() as db:
            db.upsert('service_heartbeats', ('id',), {'id': self.owner,
                'service': 'google-calendar', 'updated': time.time()})
            db.execute('DELETE FROM service_heartbeats WHERE updated<?', (time.time() - 3600,))

    def run_once(self):
        self.heartbeat()
        with self.app.store.connect() as db:
            accounts = [row['account'] for row in db.execute('SELECT account FROM google_links').fetchall()]
        for uid in accounts:
            if self.stop.is_set():
                break
            self.heartbeat()
            try:
                self.app.google.sync(uid)
            except GoogleError:
                logging.warning('Google sync deferred; details are available in account connection status.')

    def run(self):
        try:
            while not self.stop.is_set():
                try:
                    self.run_once()
                except Exception:
                    logging.warning('Calendar worker could not complete this cycle; will retry.')
                self.stop.wait(self.interval)
        finally:
            self._remove_heartbeat()

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.thread = threading.Thread(target=self.run, name='doumar-google-calendar', daemon=True)
        self.thread.start()

    def _remove_heartbeat(self):
        with self.app.store.connect() as db:
            db.execute('DELETE FROM service_heartbeats WHERE id=?', (self.owner,))

    def close(self):
        self.stop.set()
        if self.thread:
            self.thread.join(timeout=25)
        if not self.thread or not self.thread.is_alive():
            self._remove_heartbeat()


def main():
    from server.app import Application
    app = Application()
    worker = CalendarWorker(app)
    for name in ('SIGINT', 'SIGTERM'):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), lambda *_: worker.stop.set())
    try:
        worker.run()
    finally:
        worker.close()
        app.store.engine.dispose()


if __name__ == '__main__':
    main()
