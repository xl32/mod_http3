import re

from .env import H3Conf

WARNING = r".*\[http3:warn\].*no host has h3 in Protocols"


class TestStartup:
    """httpd starts with mod_http3 loaded and h3 in no host's Protocols."""

    def test_001_no_h3_host_starts(self, env):
        # Protocols lines append, so drop the base configuration's h3 for this test
        base = env._httpd_base_conf
        env._httpd_base_conf = [line for line in base if line != "Protocols h3 http/1.1"]
        try:
            conf = H3Conf(env)
            conf.start_vhost([f"test1.{env.http_tld}"], doc_root="htdocs", with_ssl=True)
            conf.end_vhost()
            conf.install()
        finally:
            env._httpd_base_conf = base
        assert env.apache_restart() == 0
        assert env.httpd_error_log.scan_recent(re.compile(WARNING), timeout=5)
        env.httpd_error_log.ignore_recent(matches=[WARNING])
        assert env.wait_udp_port(env.https_port, in_use=False)
        r = env.curl_get(env.mkurl("https", "test1", "/index.html"), options=["-k"])
        assert r.exit_code == 0, r.stderr + r.stdout
        assert r.response["status"] == 200
        assert "alt-svc" not in r.response["header"]

    def test_002_h3_host_without_ssl_still_fails(self, env):
        # h3 is asked for but no host can serve it: an error, not a silent start
        conf = H3Conf(env)
        conf.start_vhost([f"test1.{env.http_tld}"], port=env.http_port, doc_root="htdocs")
        conf.add("Protocols h3 http/1.1")
        conf.end_vhost()
        conf.install()
        assert env.apache_fail() == 0
        error = r".*no host serves HTTP/3: add h3 to Protocols"
        assert env.httpd_error_log.scan_recent(re.compile(error), timeout=5)
        env.httpd_error_log.ignore_recent(matches=[error])

    def test_003_reload_without_h3_closes_the_port(self, env):
        H3Conf(env).add_vhost_test1().install()
        assert env.apache_restart() == 0
        assert env.wait_udp_port(env.https_port)
        env.rewrite_test_conf("Protocols h3 http/1.1", "Protocols http/1.1")
        assert env.apache_reload() == 0
        assert env.wait_udp_port(env.https_port, in_use=False, timeout=10)
        env.httpd_error_log.ignore_recent(matches=[WARNING])
