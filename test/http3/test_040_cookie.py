import json

import pytest

from .env import H3Conf


def _cookie(env, crumbs):
    r = env.h3_client().get("/cgi/env.py", headers=[("cookie", c) for c in crumbs])
    assert r.status == 200, f"{r}"
    return json.loads(r.body)["http_cookie"]


class TestCookie:
    """RFC 9114 4.2.1: split Cookie fields reach the application joined with "; "."""

    @pytest.fixture(autouse=True, scope="class")
    def _class_scope(self, env):
        H3Conf(env).add_vhost_test1().install()
        assert env.apache_restart() == 0

    def test_001_crumbs_are_joined(self, env):
        assert _cookie(env, ["a=1", "b=2", "c=3"]) == "a=1; b=2; c=3"

    def test_002_one_field_is_kept(self, env):
        assert _cookie(env, ["a=1"]) == "a=1"

    def test_003_empty_crumbs_add_no_separator(self, env):
        assert _cookie(env, ["", "a=1", "", "b=2", ""]) == "a=1; b=2"


class TestCookieLimit:
    """LimitRequestFieldSize applies to the joined Cookie field."""

    @pytest.fixture(autouse=True, scope="class")
    def _class_scope(self, env):
        H3Conf(env).add_vhost_test1(extra_lines=["LimitRequestFieldSize 1000"]).install()
        assert env.apache_restart() == 0

    @pytest.mark.parametrize("extra, status", [(0, 200), (1, 431)])
    def test_001_joined_field_size(self, env, extra, status):
        # The joined field is 1000 bytes including "Cookie: " and "; ".
        r = env.h3_client().get("/", headers=[
            ("cookie", "a=" + "x" * 494),
            ("cookie", "b=" + "y" * (492 + extra)),
        ])
        assert r.status == status, f"{r}"
