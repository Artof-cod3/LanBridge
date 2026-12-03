"""sysinfo: the snapshot cache must be cheap, bounded and concurrency-safe."""

import threading
import time
import unittest
from unittest import mock

from lanbridge import sysinfo


class SnapshotCacheTest(unittest.TestCase):
    def setUp(self):
        sysinfo.reset_snapshot_cache()

    def tearDown(self):
        sysinfo.reset_snapshot_cache()

    def test_reuses_the_result_inside_the_ttl(self):
        calls = []

        def fake():
            calls.append(1)
            return {"n": len(calls)}

        with mock.patch.object(sysinfo, "_collect", fake):
            first = sysinfo.snapshot(ttl=60)
            second = sysinfo.snapshot(ttl=60)

        self.assertIs(first, second)
        self.assertEqual(len(calls), 1)

    def test_recollects_when_the_ttl_is_zero(self):
        with mock.patch.object(sysinfo, "_collect", lambda: {"t": time.monotonic()}):
            first = sysinfo.snapshot(ttl=0)
            second = sysinfo.snapshot(ttl=0)
        self.assertIsNot(first, second)

    def test_concurrent_callers_share_one_collection(self):
        calls = []

        def slow():
            calls.append(1)
            time.sleep(0.3)
            return {"ok": True}

        results = []
        with mock.patch.object(sysinfo, "_collect", slow):
            threads = [
                threading.Thread(target=lambda: results.append(sysinfo.snapshot(ttl=60)))
                for _ in range(5)
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=5)

        self.assertEqual(len(calls), 1)
        self.assertEqual(len(results), 5)
        self.assertTrue(all(item["ok"] for item in results))
