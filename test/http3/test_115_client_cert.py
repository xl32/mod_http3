import os
import re

import pytest

from pyhttpd.certs import CertificateSpec, HttpdTestCA

from .env import H3Conf

WARNING = r".*\[http3:warn\].*this host has SSLVerifyClient require"


class TestClientCert:
    """HTTP/3 cannot ask for a client certificate, so a host that requires one
    must not answer over it."""

    @pytest.fixture(autouse=True, scope="class")
    @classmethod
    def _class_scope(cls, env):
        ca = HttpdTestCA.create_root(name="h3-client-ca", store_dir=env.gen_dir)
        client = ca.issue_cert(CertificateSpec(name="h3-client", client=True))
        cls.ca_file, cls.cert, cls.key = [os.path.join(env.gen_dir, f"h3-client{n}")
                                          for n in ("-ca.crt", ".crt", ".key")]
        ca.save_cert_pem(cls.ca_file)
        client.save_cert_pem(cls.cert)
        client.save_pkey_pem(cls.key)
        cls.secure = f"secure.{env.http_tld}"

    def _conf(self, env, conf):
        conf.start_vhost([self.secure], doc_root="htdocs", with_ssl=True)
        conf.add([f"SSLCACertificateFile {self.ca_file}", "SSLVerifyClient require",
                  "Protocols h3 http/1.1"])
        conf.end_vhost()
        conf.install()
        assert env.apache_restart() == 0
        assert env.httpd_error_log.scan_recent(re.compile(WARNING), timeout=5)
        env.httpd_error_log.ignore_recent(matches=[WARNING])

    def _tcp(self, env, *options):
        return env.curl_get(env.mkurl("https", "secure", "/h3data-1k"),
                            options=["--http1.1", "-k", *options])

    def test_h3_115_01_over_another_hosts_connection(self, env):
        self._conf(env, H3Conf(env).add_h3_vhost())
        authority = f"{self.secure}:{env.https_port}"
        for server_name in (env.h3_domain, self.secure):
            r = env.h3_client(server_name=server_name).requests(
                [dict(path="/h3data-1k", authority=authority), dict(path="/h3data-1k")],
                sequential=True)
            assert r[0].status == 421, f"SNI {server_name}: {r[0]}"
            assert b"0123456789abcdef" not in r[0].body
            assert r[1].status == 200, f"SNI {server_name}: {r[1]}"

    def test_h3_115_02_tcp_is_unchanged(self, env):
        self._conf(env, H3Conf(env).add_h3_vhost())
        assert self._tcp(env).exit_code != 0
        env.httpd_error_log.ignore_recent(matches=[r".*\[ssl:error\].*"])
        r = self._tcp(env, "--cert", self.cert, "--key", self.key)
        assert r.exit_code == 0, r.stderr + r.stdout
        assert r.response["status"] == 200
        assert "alt-svc" not in r.response["header"]

    def test_h3_115_03_only_host_starts_without_http3(self, env):
        self._conf(env, H3Conf(env))
        assert env.wait_udp_port(env.https_port, in_use=False)
        r = self._tcp(env, "--cert", self.cert, "--key", self.key)
        assert r.exit_code == 0, r.stderr + r.stdout
        assert r.response["status"] == 200
