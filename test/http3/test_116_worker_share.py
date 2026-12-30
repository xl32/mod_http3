import threading
import time

import pytest

from .env import H3Conf


class TestWorkerShare:
    """One connection gets at most half of H3MaxWorkers, so its slow requests
    leave workers for the other connections."""

    @pytest.fixture(autouse=True, scope="class")
    @classmethod
    def _class_scope(cls, env):
        H3Conf(env).add_h3_vhost([
            "H3MinWorkers 4",
            "H3MaxWorkers 4",
            "<Location /slow>",
            "  SetHandler aptest-slow-stream",
            "</Location>",
        ]).install()
        assert env.apache_restart() == 0

    def test_h3_116_01_other_connection_is_served(self, env):
        slow = []
        # 6 requests of 3 seconds, 2 at a time
        t = threading.Thread(target=lambda: slow.extend(
            env.h3_client(timeout=20).requests([dict(path="/slow") for _ in range(6)])))
        t.start()
        time.sleep(1)
        start = time.monotonic()
        r = env.h3_client().get("/h3data-1k")
        took = time.monotonic() - start
        t.join()
        assert r.status == 200, f"{r}"
        assert took < 1, f"waited {took:.1f}s for a worker"
        # the rest waited and was served, oldest first
        assert [s.status for s in slow] == [200] * 6
        began = [s.data_times[0] for s in slow]
        assert max(began[0:2]) + 2 < min(began[2:4]), began
        assert max(began[2:4]) + 2 < min(began[4:6]), began


class TestDefaultWorkers:
    """With the default limits too: the pool has to start its spare workers."""

    @pytest.fixture(autouse=True, scope="class")
    @classmethod
    def _class_scope(cls, env):
        H3Conf(env).add_h3_vhost([
            "<Location /slow>",
            "  SetHandler aptest-slow-stream",
            "</Location>",
        ]).install()
        assert env.apache_restart() == 0

    def test_h3_116_10_other_connection_is_served(self, env):
        slow = []
        t = threading.Thread(target=lambda: slow.extend(
            env.h3_client(timeout=20).requests([dict(path="/slow") for _ in range(40)])))
        t.start()
        time.sleep(0.6)
        start = time.monotonic()
        r = env.h3_client().get("/h3data-1k")
        took = time.monotonic() - start
        t.join()
        assert r.status == 200, f"{r}"
        assert took < 1, f"waited {took:.1f}s for a worker"
        assert [s.status for s in slow] == [200] * 40
