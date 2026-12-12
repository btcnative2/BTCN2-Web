"""Bounded parallel SHA nonce scanning. Workers receive only 80-byte headers.
Spawn is used on every platform; no inherited Core connections or locks.
"""
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor, wait
import os
from cpu_v3 import scan, WorkerError


def cpu_limit():
    count = getattr(os, 'process_cpu_count', os.cpu_count)() or 1
    if hasattr(os, 'sched_getaffinity'):
        try: count = min(count, len(os.sched_getaffinity(0)))
        except OSError: pass
    return max(1, min(61, count))  # Windows ProcessPoolExecutor limit


def check_threads(n):
    if type(n) is not int or not 1 <= n <= cpu_limit():
        raise WorkerError('CPU Threads must be 1..%d on this machine.' % cpu_limit())
    return n


def ranges(start, count, workers):
    if not 0 <= start <= 2**32 or not 0 <= count <= 2**32-start:
        raise WorkerError('Nonce range out of bounds')
    q, r = divmod(count, workers)
    for i in range(workers):
        n = q + (i < r)
        if n: yield start, n
        start += n

_cancel = None

def _init(cancel):
    global _cancel
    _cancel = cancel


def _scan(header, target, start, count):
    return scan(header, target, start, count, _cancel)


class ParallelSHA:
    def __init__(self, threads):
        self.threads = check_threads(threads)
        self.pool = None
    def __enter__(self):
        if self.threads > 1:
            ctx = mp.get_context('spawn')
            self.cancel = ctx.Event()
            self.pool = ProcessPoolExecutor(max_workers=self.threads, mp_context=ctx,
                                            initializer=_init, initargs=(self.cancel,))
        return self
    def __exit__(self, *args):
        if self.pool:
            self.cancel.set()
            self.pool.shutdown(wait=True, cancel_futures=True)
    def scan(self, block, target, start, count, stop):
        if not self.pool: return scan(block, target, start, count, stop)
        if stop.is_set(): return None, 0
        self.cancel.clear()
        jobs = [self.pool.submit(_scan, bytes(block[:80]), target, s, n)
                for s,n in ranges(start, count, self.threads)]
        pending = set(jobs)
        try:
            while pending:
                _, pending = wait(pending, timeout=.05)
                if stop.is_set(): self.cancel.set()
            results = [f.result() for f in jobs]
        except BaseException:
            self.cancel.set()
            raise
        nonces = [nonce for nonce, _ in results if nonce is not None]
        return (min(nonces) if nonces else None), sum(n for _, n in results)
