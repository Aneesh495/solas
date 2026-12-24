"""
Solas Python SDK - Unit Test Suite
"""

import unittest
import asyncio
import json
import io
from urllib.error import HTTPError, URLError
from unittest.mock import patch
from solas_client import SolasClient, TrackInfo, SolasError, SdpNegotiationError


class TestSolasPythonSDK(unittest.TestCase):

    def setUp(self):
        self.client = SolasClient(base_url="http://127.0.0.1:8080")

    def test_signaling_url_changes_only_the_scheme(self):
        for http, ws in (("http", "ws"), ("https", "wss")):
            with self.subTest(scheme=http):
                client = SolasClient(f"{http}://relay.test/archive/http://origin/")
                self.assertEqual(
                    client.ws_url, f"{ws}://relay.test/archive/http://origin/ws"
                )

    def test_create_rpc_request_structure(self):
        req_str = self.client.create_rpc_request("join", {"room_id": "room-101", "peer_id": "usr-1"})
        data = json.loads(req_str)
        self.assertEqual(data["jsonrpc"], "2.0")
        self.assertEqual(data["id"], 1)
        self.assertEqual(data["method"], "join")
        self.assertEqual(data["params"]["room_id"], "room-101")
        self.assertEqual(data["params"]["peer_id"], "usr-1")

    def test_status_reply_always_returns_an_object_or_raises_solas_error(self):
        with patch("solas_client.urllib.request.urlopen") as urlopen:
            response = urlopen.return_value.__enter__.return_value
            response.read.return_value = b'{"rooms":[]}'
            self.assertEqual(self.client.get_status(), {"rooms": []})

            for body, message in (
                (b'["ok"]', "expected a JSON object"),
                (b'null', "expected a JSON object"),
                (b'<!doctype html>', "invalid UTF-8 or JSON"),
                (bytes([255]), "invalid UTF-8 or JSON"),
            ):
                with self.subTest(body=body):
                    response.read.return_value = body
                    with self.assertRaisesRegex(SolasError, message):
                        self.client.get_status()

    def test_health_check_closes_failed_http_response(self):
        body = io.BytesIO(b"Unavailable")
        error = HTTPError("http://relay.test/health", 503, "Unavailable", {}, body)
        with patch("solas_client.urllib.request.urlopen", side_effect=error):
            self.assertFalse(self.client.check_health())
        self.assertTrue(body.closed)

    def test_status_closes_failed_http_response(self):
        body = io.BytesIO(b"Unavailable")
        error = HTTPError("http://relay.test", 503, "Unavailable", {}, body)
        with patch("solas_client.urllib.request.urlopen", side_effect=error):
            with self.assertRaisesRegex(SolasError, "503") as raised:
                self.client.get_status()
        self.assertIs(raised.exception.__cause__, error)
        self.assertTrue(body.closed)

    def test_status_timeout_is_reported_as_a_solas_error(self):
        error = TimeoutError()
        with patch("solas_client.urllib.request.urlopen", side_effect=error):
            with self.assertRaisesRegex(SolasError, "Status request timed out") as raised:
                self.client.get_status()
        self.assertIs(raised.exception.__cause__, error)

    def test_event_dispatching(self):
        received_events = []

        def handle_peer_joined(params):
            received_events.append(params)

        self.client.on("peer_joined", handle_peer_joined)

        event_payload = json.dumps({
            "jsonrpc": "2.0",
            "method": "peer_joined",
            "params": {"peer_id": "usr-99", "display_name": "Test User"}
        })

        self.client.handle_incoming_message(event_payload)
        self.assertEqual(len(received_events), 1)
        self.assertEqual(received_events[0]["peer_id"], "usr-99")
        self.assertEqual(received_events[0]["display_name"], "Test User")

    def test_sdp_exchange_normalizes_transport_failures(self):
        exchanges = (("WHIP", self.client.whip_publish), ("WHEP", self.client.whep_subscribe))
        for protocol, exchange in exchanges:
            for error, message in (
                (URLError("server unavailable"), f"{protocol} request failed: server unavailable"),
                (TimeoutError(), f"{protocol} request timed out"),
            ):
                with self.subTest(protocol=protocol, error=type(error).__name__):
                    with patch("solas_client.urllib.request.urlopen", side_effect=error):
                        with self.assertRaisesRegex(SdpNegotiationError, message) as raised:
                            exchange("v=0")
                        self.assertIs(raised.exception.__cause__, error)

    def test_negotiation_invalid_utf8_uses_protocol_error(self):
        for protocol, exchange in (("WHIP", self.client.whip_publish),
                                   ("WHEP", self.client.whep_subscribe)):
            with self.subTest(protocol=protocol):
                with patch("solas_client.urllib.request.urlopen") as urlopen:
                    response = urlopen.return_value.__enter__.return_value
                    response.status = 201
                    response.read.return_value = b"v=0\xff"
                    with self.assertRaisesRegex(SdpNegotiationError, protocol + ".*UTF-8") as caught:
                        exchange("v=0")
                    self.assertIsInstance(caught.exception.__cause__, UnicodeDecodeError)
                    response.read.return_value = b"v=0"
                    self.assertEqual(exchange("v=0"), "v=0")

    def test_negotiation_closes_failed_http_response_bodies(self):
        for protocol, exchange in (("WHIP", self.client.whip_publish),
                                    ("WHEP", self.client.whep_subscribe)):
            with self.subTest(protocol=protocol):
                body = io.BytesIO(b"Unavailable")
                error = HTTPError("http://relay.test", 503, "Unavailable", {}, body)
                with patch("solas_client.urllib.request.urlopen", side_effect=error):
                    with self.assertRaisesRegex(SdpNegotiationError, f"{protocol}.*503"):
                        exchange("v=0")
                self.assertTrue(body.closed)

    def test_non_object_frames_do_not_interrupt_notifications(self):
        received = []
        self.client.on("peer_joined", received.append)
        for frame in ("null", "42", "true", '["method"]', '"id"'):
            with self.subTest(frame=frame), self.assertLogs("solas_sdk", level="WARNING"):
                self.client.handle_incoming_message(frame)
        self.client.handle_incoming_message(
            '{"jsonrpc":"2.0","method":"peer_joined","params":{"peer_id":"fresh"}}'
        )
        self.assertEqual(received, [{"peer_id": "fresh"}])

    def test_malformed_rpc_frames_leave_pending_request_intact(self):
        async def exercise():
            future = asyncio.get_running_loop().create_future()
            self.client._pending_responses[1] = future
            for frame in (
                '{"id":[],"result":{}}', '{"id":true,"result":{}}',
                '{"id":1.0,"result":{}}', '{"id":1,"error":null}',
                '{"id":1,"error":{"message":7}}',
                '{"id":1,"error":{"message":"bad"},"result":{}}',
                '{"id":1}', '{"method":[]}',
            ):
                with self.subTest(frame=frame), self.assertLogs("solas_sdk", level="WARNING"):
                    self.client.handle_incoming_message(frame)
                    self.assertIs(self.client._pending_responses[1], future)
                    self.assertFalse(future.done())
            self.client.handle_incoming_message('{"id":1,"result":null}')
            self.assertIsNone(await future)
            self.assertNotIn(1, self.client._pending_responses)
            error = asyncio.get_running_loop().create_future()
            self.client._pending_responses[2] = error
            self.client.handle_incoming_message('{"id":2,"error":{"message":"rejected"}}')
            with self.assertRaisesRegex(SolasError, "rejected"):
                await error
        asyncio.run(exercise())

    def test_late_response_to_cancelled_request_does_not_break_dispatch(self):
        async def exercise():
            loop = asyncio.get_running_loop()
            expired = loop.create_future()
            expired.cancel()
            fresh = loop.create_future()
            self.client._pending_responses.update({1: expired, 2: fresh})
            self.client.handle_incoming_message('{"jsonrpc":"2.0","id":1,"result":{"ignored":true}}')
            self.assertTrue(expired.cancelled())
            self.assertNotIn(1, self.client._pending_responses)
            self.client.handle_incoming_message('{"jsonrpc":"2.0","id":2,"result":{"ok":true}}')
            self.assertEqual(await fresh, {"ok": True})

        asyncio.run(exercise())

    def test_track_info_model(self):
        track = TrackInfo("trk-01", "video", 555001, simulcast=True)
        self.assertEqual(track.track_id, "trk-01")
        self.assertEqual(track.kind, "video")
        self.assertEqual(track.ssrc, 555001)
        self.assertTrue(track.simulcast)

        d = track.to_dict()
        self.assertEqual(d["track_id"], "trk-01")
        self.assertEqual(d["kind"], "video")
        self.assertEqual(d["ssrc"], 555001)


if __name__ == "__main__":
    unittest.main()
