import os
import time

import pytest

from .env import H3Conf
from .test_032_parent_socket import _parent_pid

IDLE_TIMEOUT = 60


def _children(parent):
    pids = set()
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            with open(f"/proc/{name}/stat") as fd:
                stat = fd.read()
        except OSError:
            continue
        if int(stat.rsplit(")", 1)[1].split()[1]) == parent:
            pids.add(int(name))
    return pids


class TestDrainIdle:
    """A graceful restart does not wait for an idle HTTP/3 connection's idle timeout."""

    @pytest.fixture(autouse=True, scope="class")
    def _class_scope(self, env):
        H3Conf(env).add_vhost_test1(h3_idle_timeout=IDLE_TIMEOUT).install()
        assert env.apache_restart() == 0

    def test_001_old_children_exit_before_the_idle_timeout(self, env):
        def reload_and_wait():
            parent = _parent_pid(env)
            old = _children(parent)
            assert old
            start = time.monotonic()
            assert env.apache_reload() == 0
            while old & _children(parent) and time.monotonic() - start < IDLE_TIMEOUT:
                time.sleep(0.2)
            return old & _children(parent), time.monotonic() - start

        # The probe runs while the connection is open and idle; the client
        # does not read meanwhile, like a peer that went away.
        left, took = env.h3_client(timeout=IDLE_TIMEOUT + 30).requests_probed(
            [[dict(path="/index.html")]], reload_and_wait)[0]
        assert not left, f"old children {left} still run after {took:.1f}s"
        assert took < IDLE_TIMEOUT / 2, f"old children took {took:.1f}s to exit"
