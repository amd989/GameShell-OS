"""Downloads of the launcher, not of a page: they go on when the player leaves Warehouse, and while a game runs (the
launcher stays alive under it). What they brought is unpacked by settle(), which only the launcher's round calls, so
never while a game runs: unpacking would take the processor from the game."""
import threading
from dataclasses import dataclass, field
from typing import Any, Callable

from gsgames import warehouse
from gsgames.fetch import Failed


@dataclass
class Job:
    done: Callable
    to: Any
    percent: int = 0
    headers: dict | None = None         # set when the download is whole
    error: str = ""
    settling: bool = False
    stop: threading.Event = field(default_factory=threading.Event)


class Downloads:
    def __init__(self, get=warehouse.get):
        self.get, self.jobs, self.lock = get, {}, threading.Lock()

    def start(self, key, url, to, done, size=0):
        """Downloads url into to; done(to, headers) runs later, from settle(). A key already busy is left alone.
        size: about how much it is, for what comes without its size."""
        with self.lock:
            if key in self.jobs and not self.jobs[key].error:
                return
            job = self.jobs[key] = Job(done, to)
        threading.Thread(target=self._fetch, args=(key, job, url, size), daemon=True).start()

    def _fetch(self, key, job, url, size):
        def progress(done, total):
            job.percent = min(99, done * 100 // max(1, total, size))
        try:
            headers = self.get(url, job.to, progress, job.stop)
        except Failed as x:
            job.error = str(x)
            return
        except Exception as x:                          # anything else must still end the job, or it shows "busy" forever
            job.error = "The download did not work: %s" % x
            return
        if not job.stop.is_set():
            job.percent, job.headers = 100, headers

    def _job(self, key):
        with self.lock:
            return self.jobs.get(key)

    def percent(self, key):
        """None when there is no download of key."""
        job = self._job(key)
        return None if job is None or job.error else job.percent

    def waiting(self, key):
        """Downloaded, not unpacked yet."""
        job = self._job(key)
        return bool(job and job.headers is not None and not job.error)

    def failed(self, key):
        job = self._job(key)
        return job.error if job else ""

    @property
    def busy(self):
        with self.lock:
            return any(not j.error for j in self.jobs.values())

    def cancel(self, key):
        with self.lock:
            job = self.jobs.pop(key, None)
        if job:
            job.stop.set()

    def settle(self):
        """Unpacks what was downloaded, each in a thread of its own. Called by the launcher's round only."""
        with self.lock:
            ready = [(k, j) for k, j in self.jobs.items() if j.headers is not None and not j.settling and not j.error]
            for _, j in ready:
                j.settling = True
        for key, job in ready:
            threading.Thread(target=self._settle, args=(key, job), daemon=True).start()

    def _settle(self, key, job):
        try:
            job.done(job.to, job.headers)
        except Exception as x:                          # also what nobody foresaw: the job must end
            job.error = "It could not be installed: %s" % x
            return
        with self.lock:
            if self.jobs.get(key) is job:
                del self.jobs[key]
