import pytest

from .env import H3Conf


class TestInternalRedirect:

    @pytest.fixture(autouse=True, scope="class")
    @classmethod
    def _class_scope(cls, env):
        H3Conf(env).add_h3_vhost(directives=[
            f'<Directory "{env.server_docs_dir}">',
            '    RewriteEngine On',
            '    RewriteRule ^rewrite-post$ /cgi/raw-echo.py [L]',
            '</Directory>',
        ]).install()
        assert env.apache_restart() == 0

    def test_h3_101_20_post_body_and_https(self, env):
        body = b"field=demo"
        response = env.h3_client().request(
            "POST", "/rewrite-post", body=body,
            headers=[("content-length", str(len(body)))],
        )
        assert response.status == 200, f"{response}"
        assert response.header("x-redirect-status") == "200"
        assert (response.body, response.header("x-request-https")) == (body, "on")
