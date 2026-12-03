"""Test HTTP/3 stream multiplexing over a single connection."""

import asyncio
import os
import re
import ssl
import time

import pytest

from .env import H3Conf, data_bytes

from aioquic.asyncio.client import connect
from aioquic.asyncio.protocol import QuicConnectionProtocol
from aioquic.h3.connection import H3_ALPN, H3Connection
from aioquic.h3.events import DataReceived, HeadersReceived
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamReset

N_CONCURRENT_GETS = 20
POST_BODY_LEN = 100_000


class _MuxClient(QuicConnectionProtocol):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._http = H3Connection(self._quic)
        self.status = {}
        self.body = {}
        self.done = {}
        self.first_data = {}
        self.last_data = {}
        self.max_gap = {}
        self.reset = {}

    def quic_event_received(self, event):
        if isinstance(event, StreamReset):
            self.reset[event.stream_id] = event.error_code
            if event.stream_id in self.done:
                self.done[event.stream_id].set()
        for h3_event in self._http.handle_event(event):
            sid = h3_event.stream_id
            if isinstance(h3_event, HeadersReceived):
                for k, v in h3_event.headers:
                    if k == b":status":
                        self.status[sid] = v.decode()
                if h3_event.stream_ended:
                    self.done[sid].set()
            elif isinstance(h3_event, DataReceived):
                self.body.setdefault(sid, bytearray()).extend(h3_event.data)
                now = time.monotonic()
                self.first_data.setdefault(sid, now)
                gap = now - self.last_data.get(sid, now)
                self.max_gap[sid] = max(self.max_gap.get(sid, 0), gap)
                self.last_data[sid] = now
                if h3_event.stream_ended:
                    self.done[sid].set()

    def start_get(self, authority: str, path: str, extra=()) -> int:
        sid = self._quic.get_next_available_stream_id(is_unidirectional=False)
        self.done[sid] = asyncio.Event()
        self._http.send_headers(
            stream_id=sid,
            headers=[
                (b":method", b"GET"),
                (b":scheme", b"https"),
                (b":authority", authority.encode()),
                (b":path", path.encode()),
            ] + list(extra),
            end_stream=True,
        )
        return sid

    def start_post(self, authority: str, path: str, body: bytes) -> int:
        sid = self._quic.get_next_available_stream_id(is_unidirectional=False)
        self.done[sid] = asyncio.Event()
        self._http.send_headers(
            stream_id=sid,
            headers=[
                (b":method", b"POST"),
                (b":scheme", b"https"),
                (b":authority", authority.encode()),
                (b":path", path.encode()),
                (b"content-length", str(len(body)).encode()),
            ],
            end_stream=False,
        )
        # Send body in chunks to interleave data frames.
        chunk_size = 4096
        for i in range(0, len(body), chunk_size):
            end = (i + chunk_size) >= len(body)
            self._http.send_data(sid, body[i : i + chunk_size], end)
        return sid


class TestStreamMultiplexing:
    @pytest.fixture(autouse=True, scope="class")
    def _class_scope(self, env):
        H3Conf(env).add_vhost_test1().install()
        assert env.apache_restart() == 0

    def test_001_many_concurrent_streams_one_connection(self, env):
        authority = f"test1.{env.http_tld}"

        async def run():
            config = QuicConfiguration(
                is_client=True, alpn_protocols=H3_ALPN, verify_mode=ssl.CERT_NONE, server_name=authority
            )
            async with connect(
                env.http_addr, env.https_port, configuration=config, create_protocol=_MuxClient
            ) as client:
                get_ids = [client.start_get(authority, "/index.html") for _ in range(N_CONCURRENT_GETS)]
                post_body = bytes((i % 251) for i in range(POST_BODY_LEN))
                post_id = client.start_post(authority, "/upload-does-not-exist", post_body)
                client.transmit()

                await asyncio.wait_for(
                    asyncio.gather(*(client.done[sid].wait() for sid in [*get_ids, post_id])), timeout=15
                )
                return client, get_ids, post_id

        client, get_ids, post_id = asyncio.run(run())

        for sid in get_ids:
            assert client.status[sid] == "200", f"stream {sid}: status={client.status.get(sid)}"
            assert b"mod_http3 test" in client.body[sid]

        # POST response can be 404/405, but connection must remain healthy.
        assert client.status[post_id] in ("200", "404", "405")

        pattern = re.compile(rf".*\[http3:info].*POST body={POST_BODY_LEN}.*")
        env.httpd_error_log.scan_recent(pattern, timeout=5)


class _StallingClient(_MuxClient):
    """Stops reading for a while once the first body bytes arrive."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.stall_secs = 3
        self.stalled = False

    def quic_event_received(self, event):
        super().quic_event_received(event)
        if self.body and not self.stalled:
            time.sleep(self.stall_secs)
            self.stalled = True


STALL_TIMEOUT = 1
H3_REQUEST_CANCELLED = 0x10c
BIG = "/h3data-10m"


def _config(authority, **kwargs):
    return QuicConfiguration(is_client=True, alpn_protocols=H3_ALPN,
                             verify_mode=ssl.CERT_NONE, server_name=authority, **kwargs)


def _fetch(env, paths, timeout=30):
    """GET paths on one connection with large flow-control windows, so
    that nghttp3 sends the responses one after another."""
    authority = env.h3_domain

    async def run():
        config = _config(authority, max_data=1 << 30, max_stream_data=1 << 26)
        async with connect(env.http_addr, env.https_port, configuration=config,
                           create_protocol=_MuxClient) as client:
            start = time.monotonic()
            ids = [client.start_get(authority, p) for p in paths]
            client.transmit()
            try:
                await asyncio.wait_for(
                    asyncio.gather(*(client.done[sid].wait() for sid in ids)), timeout=timeout)
            except asyncio.TimeoutError:
                pass
            return client, ids, start

    client, ids, start = asyncio.run(run())
    unfinished = [sid for sid in ids if not client.done[sid].is_set()]
    assert not unfinished, f"streams never finished: {unfinished}"
    for sid in ids:
        assert client.status.get(sid) == "200", f"stream {sid}"
    return client, ids, start


class TestQueuedResponses:
    """From httpd trunk 397f748301 and d32392b2a8: a response waiting its turn
    is not abandoned, and an abandoned one ends with a stream reset."""

    @pytest.fixture(autouse=True, scope="class")
    def _class_scope(self, env):
        H3Conf(env).add_h3_vhost([f"H3StreamTimeout {STALL_TIMEOUT}"]).install()
        assert env.apache_restart() == 0

    def test_002_queued_responses_complete(self, env):
        # responses waiting their turn behind others are not stalled
        client, ids, start = _fetch(env, [BIG] * 20)
        waited = max(client.first_data[sid] for sid in ids) - start
        if waited < 1.5 * STALL_TIMEOUT:
            pytest.skip(f"no response waited past H3StreamTimeout ({waited:.2f}s)")
        expected = data_bytes(10 * 1024 * 1024)
        for sid in ids:
            body = client.body[sid]
            assert len(body) == len(expected), f"stream {sid}: {len(body)} of {len(expected)} bytes"
            assert body == expected, f"stream {sid}: wrong content"

    def test_003_preempted_response_completes(self, env):
        # a started response pushed back by more urgent ones is not stalled
        authority = env.h3_domain

        async def run():
            config = _config(authority, max_data=1 << 30, max_stream_data=1 << 26)
            async with connect(env.http_addr, env.https_port, configuration=config,
                               create_protocol=_MuxClient) as client:
                first = client.start_get(authority, BIG)
                client.transmit()
                for _ in range(200):
                    if first in client.first_data:
                        break
                    await asyncio.sleep(0.01)
                urgent = [client.start_get(authority, BIG, [(b"priority", b"u=1")]) for _ in range(10)]
                client.transmit()
                ids = [first] + urgent
                try:
                    await asyncio.wait_for(
                        asyncio.gather(*(client.done[sid].wait() for sid in ids)), timeout=30)
                except asyncio.TimeoutError:
                    pass
                return client, first, ids

        client, first, ids = asyncio.run(run())
        unfinished = [sid for sid in ids if not client.done[sid].is_set()]
        assert not unfinished, f"streams never finished: {unfinished}"
        if client.max_gap.get(first, 0) < 1.5 * STALL_TIMEOUT:
            pytest.skip(f"stream {first} was not pushed back long enough ({client.max_gap.get(first, 0):.2f}s)")
        expected = data_bytes(10 * 1024 * 1024)
        for sid in ids:
            assert client.status.get(sid) == "200", f"stream {sid}"
            assert client.body[sid] == expected, f"stream {sid}"

    def test_004_stalled_responses_abandoned_with_reset(self, env):
        # a client that stops ACKing still loses its responses, the queued one
        # too, and each ends with a reset, not a FIN after a cut-short body;
        # this stops the server, so it runs last
        authority = env.h3_domain
        pos = os.path.getsize(env.httpd_error_log.path)

        async def run():
            config = _config(authority)
            async with connect(env.http_addr, env.https_port, configuration=config,
                               create_protocol=_StallingClient) as client:
                ids = [client.start_get(authority, BIG) for _ in range(2)]
                client.transmit()
                for _ in range(200):
                    if client.stalled:
                        break
                    await asyncio.sleep(0.05)
                assert client.stalled, "no response data arrived"
                # abandoned streams must still end, or the client hangs
                try:
                    await asyncio.wait_for(
                        asyncio.gather(*(client.done[sid].wait() for sid in ids)), timeout=10)
                except asyncio.TimeoutError:
                    pass
                return client, ids

        client, ids = asyncio.run(run())
        for sid in ids:
            env.httpd_error_log.scan_recent(re.compile(
                rf'.*HTTP/3 stream {sid} made no progress for {STALL_TIMEOUT} '
                r'seconds; abandoning the response'), timeout=5)
        unfinished = [sid for sid in ids if not client.done[sid].is_set()]
        assert not unfinished, f"abandoned streams never ended: {unfinished}"
        for sid in ids:
            assert sid in client.reset, f"stream {sid} ended without a reset, its response cut short"
            assert client.reset[sid] == H3_REQUEST_CANCELLED, f"stream {sid}: reset with {client.reset[sid]:#x}"
        assert env.apache_stop() == 0
        unclean = re.compile(r'.*AH0004[56]: child process')
        with open(env.httpd_error_log.path) as fd:
            fd.seek(pos)
            lines = [l for l in fd if unclean.match(l)]
        env.httpd_error_log.ignore_recent(matches=[unclean.pattern])
        assert not lines, "".join(lines)
