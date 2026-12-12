"""Measure actual Windows SHA scanner throughput without an easy regtest target."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import threading
import time
from parallel_sha import ParallelSHA


if __name__ == '__main__':
    for threads in (1, 2):
        start = time.monotonic()
        with ParallelSHA(threads) as engine:
            nonce, count = engine.scan(bytes(80), 0, 0, 3000000, threading.Event())
        elapsed = time.monotonic() - start
        assert nonce is None and count == 3000000
        print(f'{threads} SHA workers: {count / elapsed:.0f} H/s over {elapsed:.2f}s')
