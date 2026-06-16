import threading
import time


class RateLimiter:
    def __init__(self, qps: float, max_concurrency: int):
        self.qps = max(qps, 0.1)
        self.interval = 1.0 / self.qps
        self.semaphore = threading.Semaphore(max_concurrency)
        self.lock = threading.Lock()
        self.last_ts = 0.0

    def acquire(self):
        self.semaphore.acquire()
        with self.lock:
            now = time.time()
            sleep_for = self.interval - (now - self.last_ts)
            if sleep_for > 0:
                time.sleep(sleep_for)
            self.last_ts = time.time()

    def release(self):
        self.semaphore.release()
