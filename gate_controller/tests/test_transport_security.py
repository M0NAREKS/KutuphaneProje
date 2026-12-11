import logging
import secrets
import shutil
import ssl
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread
from unittest.mock import MagicMock

import httpx
import pytest

from gate_controller.config import Config
from gate_controller.services.api_client import ApiClient, ApiUnavailableError


@pytest.fixture
def heartbeat_server():
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            requests.append((self.path, self.headers["X-Device-Key"]))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"ok": true}')

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        yield server, requests


def test_loopback_development_ignores_proxy_environment(monkeypatch, heartbeat_server):
    server, requests = heartbeat_server
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    monkeypatch.delenv("NO_PROXY", raising=False)
    worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    worker.start()
    try:
        config = Config(
            api_base_url=f"http://127.0.0.1:{server.server_port}",
            device_api_key="local-dev-key",
        )
        api = ApiClient(config)
        try:
            api.send_heartbeat()
        finally:
            api.close()
        assert requests == [("/api/v1/devices/heartbeat", "local-dev-key")]
    finally:
        server.shutdown()
        worker.join()


@pytest.mark.parametrize(
    ("url", "key", "invalid_setting"),
    [
        ("http://192.0.2.5:8000", "local-dev-key", "API_BASE_URL"),
        ("https://pi-host:99999", "local-dev-key", "API_BASE_URL"),
        ("https://user:password@pi-host", "local-dev-key", "API_BASE_URL"),
        ("https://@pi-host", "local-dev-key", "API_BASE_URL"),
        ("https://pi-host/api/", "local-dev-key", "API_BASE_URL"),
        ("https://pi-host/?query=value", "local-dev-key", "API_BASE_URL"),
        ("https://pi-host/#fragment", "local-dev-key", "API_BASE_URL"),
        ("https://pi-host", "local-dev-key", "DEVICE_API_KEY"),
        ("http://127.0.0.1", "replace_with_local_key", "DEVICE_API_KEY"),
    ],
)
def test_gate_configuration_rejects_unsafe_values(tmp_path, monkeypatch, url, key, invalid_setting):
    monkeypatch.setenv("API_BASE_URL", url)
    monkeypatch.setenv("DEVICE_API_KEY", key)
    with pytest.raises(ValueError, match=invalid_setting):
        Config.from_env(tmp_path / ".env")


def test_gate_configuration_rejects_id_that_backend_cannot_register(tmp_path, monkeypatch):
    monkeypatch.setenv("DEVICE_ID", "GATE 01")
    monkeypatch.setenv("DEVICE_API_KEY", "local-dev-key")
    monkeypatch.setenv("API_BASE_URL", "http://127.0.0.1:8000")
    with pytest.raises(ValueError, match="DEVICE_ID"):
        Config.from_env(tmp_path / ".env")


def test_gate_credentials_are_excluded_from_network_error_logs(caplog):
    key = "local-dev-key"
    transport = MagicMock()
    transport.post.side_effect = httpx.ConnectError(f"diagnostic with credential: {key}")
    config = Config(device_api_key=key)
    with pytest.raises(ApiUnavailableError) as error:
        ApiClient(config, client=transport).send_heartbeat()
    with caplog.at_level(logging.WARNING):
        logging.getLogger(__name__).warning("%s", error.value)
    assert key not in caplog.text
    assert "ConnectError" in caplog.text


def test_malformed_ca_file_is_rejected_before_connecting(tmp_path, monkeypatch):
    ca_file = tmp_path / "unreadable.pem"
    ca_file.write_text("not a certificate", encoding="ascii")
    monkeypatch.setenv("API_BASE_URL", "https://localhost:8000")
    monkeypatch.setenv("DEVICE_API_KEY", secrets.token_hex(32))
    monkeypatch.setenv("TLS_CA_FILE", str(ca_file))
    with pytest.raises(ValueError, match="TLS_CA_FILE"):
        ApiClient(Config.from_env(tmp_path / ".env"))


def test_stalled_heartbeat_uses_configured_read_timeout():
    request_arrived = Event()
    release_request = Event()

    class StalledServer(BaseHTTPRequestHandler):
        def do_POST(self):
            request_arrived.set()
            release_request.wait(timeout=5)

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), StalledServer) as server:
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        worker.start()
        try:
            api = ApiClient(Config(
                api_base_url=f"http://127.0.0.1:{server.server_port}", http_timeout_seconds=0.1
            ))
            try:
                with pytest.raises(ApiUnavailableError, match="ReadTimeout"):
                    api.send_heartbeat()
            finally:
                api.close()
            assert request_arrived.is_set()
        finally:
            release_request.set()
            server.shutdown()
            worker.join()


@pytest.mark.skipif(shutil.which("openssl") is None, reason="openssl is required for a temporary TLS certificate")
def test_https_requires_trusted_ca_and_matching_hostname(tmp_path, monkeypatch, heartbeat_server):
    server, requests = heartbeat_server
    certificate = tmp_path / "test-ca.pem"
    private_key = tmp_path / "private-key.pem"
    subprocess.run(
        [
            "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
            "-subj", "/CN=gate-test", "-addext", "subjectAltName=IP:127.0.0.1",
            "-keyout", str(private_key), "-out", str(certificate),
        ],
        check=True,
        capture_output=True,
        timeout=20,
    )
    server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_context.load_cert_chain(certificate, private_key)
    server.socket = server_context.wrap_socket(server.socket, server_side=True)
    worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    worker.start()
    key = secrets.token_hex(32)
    monkeypatch.setenv("DEVICE_API_KEY", key)
    monkeypatch.delenv("TLS_CA_FILE", raising=False)

    def heartbeat(host):
        monkeypatch.setenv("API_BASE_URL", f"https://{host}:{server.server_port}")
        api = ApiClient(Config.from_env(tmp_path / ".env"))
        try:
            api.send_heartbeat()
        finally:
            api.close()

    try:
        with pytest.raises(ApiUnavailableError):
            heartbeat("127.0.0.1")
        monkeypatch.setenv("TLS_CA_FILE", str(certificate))
        with pytest.raises(ApiUnavailableError):
            heartbeat("localhost")
        assert requests == []
        heartbeat("127.0.0.1")
        assert requests == [("/api/v1/devices/heartbeat", key)]
    finally:
        server.shutdown()
        worker.join()
