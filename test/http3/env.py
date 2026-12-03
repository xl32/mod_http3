import os
import socket
import time

import pytest

from pyhttpd.env import HttpdTestEnv, HttpdTestSetup
from pyhttpd.conf import HttpdConf
from pyhttpd.certs import Credentials


DATA_SIZES = {"h3data-0": 0, "h3data-1k": 1024, "h3data-100k": 100 * 1024,
              "h3data-1m": 1024 * 1024, "h3data-10m": 10 * 1024 * 1024}


def known_bug(failed: bool, reason: str):
    # an xfail mark would also turn the error log check at teardown into
    # an xfail, hiding whatever else the test made httpd log
    if failed:
        pytest.xfail(reason)


def data_bytes(size: int) -> bytes:
    """Content that shows where a misplaced chunk came from."""
    line = b"0123456789abcdef" * 4
    out = bytearray()
    while len(out) < size:
        out += b"%08d:" % len(out) + line + b"\n"
    return bytes(out[:size])


class H3TestSetup(HttpdTestSetup):
    """Loads mod_http3 in addition to the standard test modules."""

    def _make_htdocs(self):
        super()._make_htdocs()
        for name, size in DATA_SIZES.items():
            with open(os.path.join(self.env.server_docs_dir, name), "wb") as fd:
                fd.write(data_bytes(size))

    def _make_modules_conf(self):
        super()._make_modules_conf()
        path = self.env.mod_http3_path
        if not os.path.isfile(path):
            raise RuntimeError(
                f"mod_http3.so not found at {path} - run `cmake --build build` first"
            )
        with open(os.path.join(self.env.server_dir, "conf/modules.conf"), "a") as fd:
            fd.write(f'LoadModule http3_module "{path}"\n')
            cgid_path = os.path.join(self.env.libexec_dir, "mod_cgid.so")
            if os.path.isfile(cgid_path):
                fd.write(f'LoadModule cgid_module "{cgid_path}"\n')


class H3TestEnv(HttpdTestEnv):
    def __init__(self, pytestconfig=None):
        super().__init__(pytestconfig=pytestconfig)
        self._mod_http3_path = self.config.get("test", "mod_http3_path")
        self._test_cert_file = self.config.get("test", "test_cert_file")
        self._test_key_file = self.config.get("test", "test_key_file")

        self._static_creds = Credentials(
            name="localhost",
            cert=open(self._test_cert_file, "rb").read(),
            pkey=open(self._test_key_file, "rb").read(),
        )
        self._static_creds._cert_file = self._test_cert_file
        self._static_creds._pkey_file = self._test_key_file
        self._httpd_log_modules = ["http3", "ssl"]
        self.add_httpd_conf(["Protocols h3 http/1.1"])

    @property
    def mod_http3_path(self) -> str:
        return self._mod_http3_path

    @property
    def test_cert_file(self) -> str:
        return self._test_cert_file

    @property
    def test_key_file(self) -> str:
        return self._test_key_file

    def issue_certs(self) -> None:
        return

    def get_credentials_for_name(self, dns_name):
        return [self._static_creds]

    def get_ca_pem_file(self, hostname):
        if len(self.get_credentials_for_name(hostname)) > 0:
            return self._test_cert_file
        return None

    # The helpers below are as in the httpd trunk test suite, so its tests run here.
    @property
    def h3_domain(self) -> str:
        return f"test1.{self.http_tld}"

    def h3_get(self, url, options=None):
        return self.curl_raw([url], options=["--http3-only", "-k"] + (options or []))

    def h3_client(self, **kwargs):
        from pyhttpd.h3client import H3Client
        return H3Client(self, **kwargs)

    @staticmethod
    def set_httpd_env(name, value):
        """apachectl inherits the environment; None removes the variable."""
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value

    @staticmethod
    def udp_port_in_use(port: int) -> bool:
        s = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)
        try:
            s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
            s.bind(("::", port))
            return False
        except OSError:
            return True
        finally:
            s.close()

    def wait_udp_port(self, port: int, in_use: bool = True, timeout: float = 5) -> bool:
        end = time.monotonic() + timeout
        while self.udp_port_in_use(port) != in_use:
            if time.monotonic() >= end:
                return False
            time.sleep(0.1)
        return True

    @staticmethod
    def free_udp_port() -> int:
        s = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)
        try:
            s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
            s.bind(("::", 0))
            return s.getsockname()[1]
        finally:
            s.close()

    def rewrite_test_conf(self, old: str, new: str):
        """Replace text in the installed configuration, for a graceful restart."""
        with open(self._test_conf) as fd:
            conf = fd.read()
        assert old in conf, f"{old!r} not in {self._test_conf}"
        with open(self._test_conf, "w") as fd:
            fd.write(conf.replace(old, new))

    def setup_httpd(self, setup=None):
        if setup is None:
            setup = H3TestSetup(env=self)
        return super().setup_httpd(setup=setup)


class H3Conf(HttpdConf):
    def __init__(self, env: H3TestEnv):
        super().__init__(env)

    def add_h3_protocol(self):
        self.add("Protocols h3 http/1.1")
        return self

    def add_h3_vhost(self, directives=None, domain=None):
        """test1 alone on the https port, serving HTTP/3 and /cgi/."""
        self.start_vhost([domain or self.env.h3_domain], port=self.env.https_port,
                         doc_root="htdocs", with_ssl=True)
        self.add(f"H3Port {self.env.https_port}")
        self.add_h3_protocol()
        self.add(directives or [])
        self.end_vhost()
        return self

    def add_vhost_test1(
        self,
        proxy_self=False,
        h2proxy_self=False,
        h3_port=True,
        h3_max_concurrent_streams=None,
        h3_stream_buffer_size=None,
        h3_max_request_body_size=None,
        h3_max_response_body_size=None,
        h3_alt_svc=None,
        h3_alt_svc_max_age=None,
        h3_handshake_timeout=None,
        h3_idle_timeout=None,
        h3_address_validation=None,
        h3_socket_buffer_size=None,
        h3_session_tickets=None,
        h3_early_data=None,
        h3_stream_timeout=None,
        h3_max_stream_errors=None,
        h3_qpack_table_capacity=None,
        h3_qpack_blocked_streams=None,
        h3_min_workers=None,
        h3_max_workers=None,
        h3_max_worker_idle_seconds=None,
        extra_lines=None
    ):
        self.start_vhost(
            [f"test1.{self.env.http_tld}"],
            doc_root="htdocs",
            with_ssl=True,
        )
        if h3_port:
            port = h3_port if not isinstance(h3_port, bool) else self.env.https_port
            self.add(f"H3Port {port}")

        if h3_max_concurrent_streams is not None:
            self.add(f"H3MaxConcurrentStreams {h3_max_concurrent_streams}")
        if h3_stream_buffer_size is not None:
            self.add(f"H3StreamBufferSize {h3_stream_buffer_size}")
        if h3_max_request_body_size is not None:
            self.add(f"H3MaxRequestBodySize {h3_max_request_body_size}")
        if h3_max_response_body_size is not None:
            self.add(f"H3MaxResponseBodySize {h3_max_response_body_size}")
        if h3_alt_svc is not None:
            val = "on" if h3_alt_svc is True else ("off" if h3_alt_svc is False else h3_alt_svc)
            self.add(f"H3AltSvc {val}")
        if h3_alt_svc_max_age is not None:
            self.add(f"H3AltSvcMaxAge {h3_alt_svc_max_age}")
        if h3_handshake_timeout is not None:
            self.add(f"H3HandshakeTimeout {h3_handshake_timeout}")
        if h3_idle_timeout is not None:
            self.add(f"H3IdleTimeout {h3_idle_timeout}")
        if h3_address_validation is not None:
            val = "on" if h3_address_validation is True else ("off" if h3_address_validation is False else h3_address_validation)
            self.add(f"H3AddressValidation {val}")
        if h3_socket_buffer_size is not None:
            self.add(f"H3SocketBufferSize {h3_socket_buffer_size}")
        if h3_session_tickets is not None:
            val = "on" if h3_session_tickets is True else ("off" if h3_session_tickets is False else h3_session_tickets)
            self.add(f"H3SessionTickets {val}")
        if h3_early_data is not None:
            self.add(f"H3EarlyData {'on' if h3_early_data else 'off'}")
        if h3_stream_timeout is not None:
            self.add(f"H3StreamTimeout {h3_stream_timeout}")
        if h3_max_stream_errors is not None:
            self.add(f"H3MaxStreamErrors {h3_max_stream_errors}")
        if h3_qpack_table_capacity is not None:
            self.add(f"H3QpackTableCapacity {h3_qpack_table_capacity}")
        if h3_qpack_blocked_streams is not None:
            self.add(f"H3QpackBlockedStreams {h3_qpack_blocked_streams}")
        if h3_min_workers is not None:
            self.add(f"H3MinWorkers {h3_min_workers}")
        if h3_max_workers is not None:
            self.add(f"H3MaxWorkers {h3_max_workers}")
        if h3_max_worker_idle_seconds is not None:
            self.add(f"H3MaxWorkerIdleSeconds {h3_max_worker_idle_seconds}")

        self.add("Protocols h3 http/1.1")
        for line in extra_lines or []:
            self.add(line)
        self.end_vhost()
        return self
