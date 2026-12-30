import pytest

from .env import H3Conf


class TestResponseHeaders:
    """Every response header is sent, however many there are."""

    @pytest.fixture(autouse=True, scope="class")
    @classmethod
    def _class_scope(cls, env):
        H3Conf(env).add_h3_vhost([
            "<Location /h3data-1k>",
            *[f"  Header add X-Filler {i}" for i in range(200)],
            "  Header set Content-Security-Policy \"default-src 'self'\"",
            "</Location>",
        ]).install()
        assert env.apache_restart() == 0

    def test_h3_043_01_more_than_64_headers(self, env):
        r = env.h3_client().get("/h3data-1k")
        assert r.status == 200, f"{r}"
        assert r.header_values("x-filler") == [str(i) for i in range(200)]
        assert r.header("content-security-policy") == "default-src 'self'"
        assert len(r.body) == 1024
