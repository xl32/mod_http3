# mod_http3 in httpd trunk: what this fork took

mod_http3 lives in Apache httpd trunk under `modules/http3` since #888
(2026-10-30). This table maps every trunk change and PR to where it is in
this fork (version tag, commit, branch), and says why one was not taken.

Checked against trunk `003eac8a11` (2027-01-01) and this fork at `v0.0.83`.
PR and review states are as of 2027-01-02.
PR numbers are apache/httpd pull requests. "—" in the PR column means a
commit pushed to trunk directly.

Branches: every port is on `master`. Before v0.0.77 work went through
feature branches, named where they exist. PRs we sent to Apache were made
from branches of xl32/httpd, given as `httpd:<branch>`.

## Taken

| PR | Trunk commit | Change | Here | Version | Branch |
|----|--------------|--------|------|---------|--------|
| #888 | 926afa978d | GSoC code moved into trunk | base of the `trunk` branch | v0.0.70 | `trunk` |
| #944 | 786eaab9e1 | Run the post_read_request hooks | 32c24afc97 | v0.0.75 | `fix/h3-stream-limit-idle-skip` |
| #940 | 4176af7d93 | Keep the child's threads off the child pool | a6d09ffaa3; scratch pool per retry in afe9e391f4 | v0.0.76, v0.0.81 | `fix/h3-stream-limit-idle-skip`, `master` |
| #942 | f4b5b1a5c8 | Send the final GOAWAY at once when the child stops | a815eccdde, without trunk's `final_goaway_sent` field | v0.0.76 | `fix/h3-stream-limit-idle-skip` |
| #947 | 80a9294000 | Session allocator race, stuck graceful drain, blocked-stream spin. Ours, `httpd:h3-stability-fixes` | 0882a5c, dca480e, 870661a | v0.0.72 | `trunk-bugfixes` |
| — | e332947e74 | Allocator mutex on the session pool | 0882a5c (same fix) | v0.0.72 | `trunk-bugfixes` |
| #948 | c98b68c230 | HTTP/3 certificate from mod_ssl, selected by SNI. Ours, `httpd:h3-ssl-cert-inherit` | af68854dfe, ebaef8b3fc, edaf884 | v0.0.71 | `ssl-cert-inheritance`  |
| #948 (vhost order) | c98b68c230 | HTTP/3 served from the first-defined SSL virtual host, mod_ssl's default. Ours, `httpd:h3-ssl-cert-inherit` 5e3610e759 | "Serve HTTP/3 from the first virtual host defined" | v0.0.82 | `master` |
| #951 | 68b246ec76 | QUIC transport on ngtcp2, with 0-RTT, GSO/GRO, SO_REUSEPORT buckets, parent socket, window autotuning. Ours, `httpd:h3-ngtcp2` | c7cf1e0 and the v0.0.72–v0.0.74 series; 3ba3f60e6b (= trunk 078473d715) | v0.0.72–v0.0.74, v0.0.77 | `ngtcp2-0rtt`, `h3-udp-gso`, `h3-flow-window`, `h3-reuseport`, `h3-bind-early` |
| #993 (test) | 68d7f70f7f | test_h3_014_04: children exit cleanly over start/request/stop cycles | a803203a74 | v0.0.78 | `master` |
| #1033 | 2fda7087d4 | Docs: connection migration, slowness, ngtcp2. Ours, `httpd:h3-docs` | 921f4609df | v0.0.78 | `master` |
| #1036 | feedd4c4f2 | CONNECT crash, three lifetime bugs. Ours, `httpd:h3-sec-fixes` | f3fb57c159, e39a3c3fa8 | v0.0.78 | `master` |
| #1058 | d4b067b214 | Request kept until its response is queued, reset requests not run, closed streams freed | 81383adf71 | v0.0.79 | `master` |
| — | 0b9dee4116 | Free a request stream reset before its headers were read | 81383adf71 | v0.0.79 | `master` |
| — | 756c340d54 | Stop reading a request stream the server rejects | 81383adf71 | v0.0.79 | `master` |
| #1069 | 7f1a07f2a5 | Bind the QUIC socket to the Listen address | b12fa763c4 | v0.0.79 | `master` |
| #1070 | 86dc86575f | IP-based virtual host by destination address | ef339681cd | v0.0.80 | `master` |
| #985 | 1ed0ef2145 | Apply LimitRequestLine | c9ef4abd98 | v0.0.80 | `master` |
| #1078 | b96ce24437 | Answer ap_ssl_var_lookup() | 3b647ec4c7 | v0.0.80 | `master` |
| — | 19a3fec5bd | Fix slow downloads with the ngtcp2 backend (ngtcp2 part) | cb2a7e318f | v0.0.80 | `master` |
| — | 397f748301 | Don't abandon responses only waiting their turn | ab3120844f | v0.0.80 | `master` |
| — | d32392b2a8 | Reset the stream of a response that is given up on | 25be18d745 | v0.0.80 | `master` |
| — | 4af1bdb4cb | Refuse connections turned away at graceful stop or H3MaxConnections | 30f7411fac | v0.0.81 | `master` |
| — | 5c58daaf2d | Keep QPACK inserts ahead of the header blocks using them | 96b07404f5 | v0.0.81 | `master` |
| — | 8b6d599495 | Wake the event thread with at most one datagram outstanding | 6edc4c8895 | v0.0.81 | `master` |
| #1273 (open) | — | `:authority` takes precedence over Host | 4526e7a2b3 | v0.0.81 | `master` |
| #1242 (open) | — | Request body and TLS environment kept across internal redirects | cc08a76650 | v0.0.81 | `master` |
| #941 (part 2) | 8cef35750f | Grace deadline, final GOAWAY and rapid close when draining, not only when stopping | "Apply the stop grace period and rapid close when draining too", with the new test_041 | v0.0.82 | `master` |
| #1201 (open, changes requested 2026-12-07) | — | Split `Cookie` fields joined with `; ` (RFC 9114 4.2.1), LimitRequestFieldSize on the result (BZ 70397) | "Preserve split Cookie fields", tests as test_040 | v0.0.82 | `master` |
| #1285 (open, approved 2026-12-27; problem of #1073) | — | Start without HTTP/3, with a warning, when the module is loaded and no host has `h3` in Protocols; a reload that removes `h3` closes the QUIC port | "Start without HTTP/3 when no host has h3 in Protocols", tests as test_042. Our PR #1285, from `httpd:h3-no-h3-host` | v0.0.82 | `master` |
| #1332 (open) | — | Send all response headers, not only the first 63 | "Send all response headers", tests as test_043 | v0.0.83 | `master` |
| #1418 (open) | — | Count a request towards H3MaxConcurrentStreams until its worker is done. Ours, from `httpd:h3-running-requests` | "Count a request towards H3MaxConcurrentStreams until its worker is done", tests as test_114 | v0.0.83 | `master` |

## Skipped on purpose

| PR | Trunk commit | Change | Why not |
|----|--------------|--------|---------|
| #935 (OpenSSL part) | 749267d812 | `SSL_CTX_set_domain_flags()` | Only for OpenSSL's own QUIC stack. This fork runs ngtcp2, with OpenSSL only for TLS. The event pump budget from the same PR is under Not taken yet. |
| #938 | b6c1863799 | Build against nghttp3 older than 1.16 | Our packages require nghttp3 1.18 or newer, which has `nghttp3_conn_is_drained2()`. |
| #939 | 1f90411090 | Do not ask for the write state of a concluded stream | A workaround for OpenSSL < 3.5.7 `SSL_get_stream_write_state()`. That function belongs to the OpenSSL QUIC transport, which this fork does not have. |
| #888 (GSoC, `skip_ngh3_read`) | 926afa978d | Keep the connection after a "non-fatal" `nghttp3_conn_read_stream()` error and stop reading that stream | Wrong for us. `nghttp3_err_is_fatal()` flags only errors below -900, so this keeps connections after QPACK decompression failures (-401) and H3 frame errors (-601), which RFC 9114 and RFC 9204 make connection errors. nghttp3 documents any negative return as a connection error after which only `nghttp3_conn_del` is safe. The skipped bytes are never reported as consumed, so flow-control credit is not returned. The real stream-level errors, `NGHTTP3_ERR_MALFORMED_HTTP_HEADER` and `_MESSAGING`, are already handled per stream here (`is_malformed_request_error`, since v0.0.62). |
| #940 (`listen_stop_cleanup`) | 4176af7d93 | Pre-cleanup that stops the listener of a draining child | a6d09ffaa3 stops the threads from a pre-cleanup of the child pool in every case, which covers the draining child too. |
| #941 (part 1) | 8cef35750f | `SSL_SHUTDOWN_FLAG_NO_STREAM_FLUSH` on rapid shutdown | OpenSSL QUIC transport only. ngtcp2 closes without waiting for stream acknowledgements. Part 2 is under Not taken yet. |
| #942 (`final_goaway_sent`) | f4b5b1a5c8 | Session field that records the final GOAWAY | a815eccdde calls `nghttp3_conn_shutdown()` once, when the stop deadline is set, so no new field is needed. |
| #993 (module part) | 68d7f70f7f | Free each stream's `qstream` in session destroy; detached port acquirer thread | With ngtcp2, `h3q_conn_free()` already frees every stream of the connection. Our port acquirer is joined on child stop, which needs no running flag. |
| #1015 | 2692c8d26c | Remove a duplicate allocator mutex | The duplicate came from merging #993 and #947 in trunk. `h3_locked_pool_create()` here creates one. |
| — | 37ded928c3 | Unique `c->id` per worker (cgid PID collision) | Not needed here: this fork has set `c->id` from `h3_conn_id_seq` since v0.0.17. |
| — | 23e60ffb7e | Build with `--enable-maintainer-mode` on macOS | Fixes duplicate typedefs that clang on macOS rejects under httpd's autoconf maintainer flags. We build with CMake on Linux and Windows. |
| — | 19a3fec5bd (OpenSSL part) | The OpenSSL QUIC backend half of the download fix | OpenSSL QUIC transport only. |
| #1038, #1074, #1043, #1205 | 44147d98a4, 477078fb3b, 0d64b6d3ea, 48091f319c | OpenSSL QUIC as a second transport (`--with-http3-quic=openssl`) and its fixes | ngtcp2 only. Trunk's own `h3q.h` says the OpenSSL backend has no 0-RTT, no stateless reset or Retry secret, no window autotuning cap and no connection ID routing. Our SO_REUSEPORT buckets rely on that routing. |
| #1068 | c94c5c0740 | Static build of the QUIC transport sources | httpd autoconf `--enable-http3=static` only. We build a DSO with CMake. |
| #1213 | a3ce0c8baf | Module headers in `make depend` | httpd autoconf build only. |
| #943, #945, #1012, #1035, #1122, #1148, #1195, #1212, 13fb488290, c5f5280767 | — | Trunk tests, CI and the connection migration notes | Written for the httpd test tree and CI. This fork keeps its own suite in `test/` and its own interop CI, and ports a trunk test together with the fix it covers. #1012 documents migration, which we cover in v0.0.78 (921f4609df). |
| — | 3720c587c4, a0b1a1ffc7 | `modules/http3/README.md` | Describes building inside the httpd tree. This fork has its own README and `docs/`. |
| #1093 (open) | — | CI: verify the HTTP/3 dependency source archives | httpd CI only. Our packages verify their sources in their own build. |
| #1244 (closed) | — | Request body spooling, first version | Replaced by #1246, see Not taken yet. |
| #1278 (open) | — | Reject a Host that differs from `:authority` with 400 | Competes with #1273, which we shipped: `:authority` wins and the client's Host is kept in `H3_ORIGINAL_HOST`, the same lenient behaviour as mod_http2. |
| #1323 (open) | — | Apply SSLVerifyClient and SSLRequire to HTTP/3 requests | A change to mod_ssl, which we do not ship. We take a host with `SSLVerifyClient require` off HTTP/3 ourselves (v0.0.83, tests as test_115); settings in a location stay open until mod_ssl has this. |
| #1344 (open) | — | Apply SSLVHostSNIPolicy to HTTP/3 requests | Needs a new optional function in mod_ssl. |
| #1346 (open) | — | Close the connection on an HTTP/3 connection error | Removes `skip_ngh3_read`, which we never took (above): we close the connection and run no request after such an error. Its `ngh3_dead` guards are worth copying: `drain_one_stream()` and `drain_ready_streams()` can still call `nghttp3_conn_close_stream()` and `nghttp3_conn_set_stream_user_data()` after one, when nghttp3 allows only `nghttp3_conn_del()`. |
| #1434 (open) | — | Remove the remaining `strcpy()`, `strcat()` and `sprintf()` calls | Its only mod_http3 file is `h3q_ossl_addr.c`, of the OpenSSL QUIC transport. |
| #1099 (closed) | — | Worker races and QPACK encoder desync | Closed without merging, and none of it is needed here. QPACK ordering: fixed by 5c58daaf2d (v0.0.81). Hash snapshots: every `session->streams` walk runs on the event thread under the session lock, none nested, and `drain_ready_streams()` already snapshots. Response headers from `r->pool`: a request goes to a worker only once its body is complete, so the event thread no longer allocates from `h3s->pool` by then. Atomic `aborted`/`ngh3_dead`: no behaviour change. `H3QpackEncoderTableCapacity`: a workaround for the ordering bug. Its note about clearing the wakeup flag before draining runs the other way from 8b6d599495: done like that, the flag can stay set with nothing queued, and no wakeup is sent again. |
| #1072 (closed) | — | `__NR_bpf` fallback for old kernel headers | Rejected in Apache: build against headers that have the feature. Our oldest target, el7, has `__NR_bpf` in its kernel headers (RHEL 7 backported it), and arm64 builds start at el8. |
| #1073 (closed) | — | `H3Engine On\|Off` (BZ 70367) | Directive not taken: `Protocols h3` already turns HTTP/3 on per virtual host. The problem behind it is under Not taken yet. |
| #949 (closed) | — | QUIC socket bound in the parent, one SO_REUSEPORT socket per bucket. Ours, `httpd:h3-parent-socket` | Nothing to take: closed because it went into trunk as part of #951. Here since v0.0.72 (ec8ed19, df4a504). |

## Not taken yet

Items that are neither ported nor ruled out.

| PR | Trunk commit | Change | Notes |
|----|--------------|--------|-------|
| #935 (pump part) | 749267d812 | Event thread runs up to 32 packet-read rounds per wakeup (`H3_PUMP_BUDGET`) and reads again after every 8 sessions | Performance only. Benchmark before taking it. |
| #888 (GSoC) | 926afa978d | Handshake failures with `err=0xc` (client closed) logged at debug instead of error | Less log noise. Minor. |
| #1246 (open) | — | Spool request bodies above H3RequestBodySpoolSize to a temp file (BZ 70412) | 500 lines, new directive, by a committer. A tester found that proxied uploads above the limit failed with 502; fixed in the PR on 2026-12-30. No formal review yet. Wait for the merge. |
| #1407 (open) | — | Reset the stream of a response that breaks off | We have the bug: a response cut short by its backend looks complete. No review yet. Port next. |
| #1324 (open) | — | Apply LimitRequestBody | We have the bug; only H3MaxRequestBodySize applies. Take the `h3_filter.c` part; the rest is for HTTP/2 on trunk. No review yet. Port next. |
| #1345 (open) | — | Apply SSLProtocol and the TLS 1.3 SSLCipherSuite of the host | We have the bug. Uses mod_ssl's `init_server` hook, which we have since v0.0.83. No review yet. Port next. |
| #1406 (open) | — | Alt-Svc on proxied responses and after internal redirects (BZ 70427) | We have the bug: proxied responses carry no Alt-Svc, nor do those after an internal redirect, such as a rewrite in `.htaccess`. No review yet. Port next. |
| #1404 (open) | — | Do not hold a response to H3StreamBufferSize per round trip (BZ 70426) | We have the bug: 1 MB takes 1.9 s at 100 ms. Allows 8 MB unacknowledged per stream, so look at memory first. Also fixes a response cut off when its handler pauses for longer than H3StreamTimeout; our stall check is the same. No review yet. |
| #1331 (open) | — | Apply HttpProtocolOptions to the request line | nghttp3 rejects bad methods and spaces already; a `#` in the path is accepted. No review yet. |
| #1352 (open) | — | Refuse a handshake without ALPN | We accept a client that sends no ALPN; a wrong one is refused. No review yet. Port next. |
| #1410 (open) | — | Send 103 Early Hints as an interim response | On 2.4 the hint is lost and the final response is right. No review yet. |
| #1438 (open) | — | NEW_TOKEN for returning clients, who then need no Retry; `H3AddressValidation auto`; tell ngtcp2 that a Retry validated the address | We have the bug of the last part: `h3q_conn_new()` does not set `settings.token`, so ngtcp2 keeps to three times the received bytes and a long certificate chain can take another round trip. No review yet. Port that and the tokens next; `auto` after a review. |
| #1431 (open) | — | HTTP/3 part in `server-status`, and `http3-status` for all children | New feature, 380 lines in a new file, with shared memory. Not tried on Windows by its author. No review yet. Wait. |
