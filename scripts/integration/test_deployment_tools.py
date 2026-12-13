"""Gerçek TLS el sıkışması ve paket kapsamı doğrulaması."""

import os
import socket
import ssl
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

import pytest

from scripts.deployment.package_release import create_package
from scripts.deployment.site_tls import create_ca, issue, verify


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    path = tmp_path_factory.mktemp("site")
    ca, server = path / "ca", path / "server"
    create_ca(ca)
    issue(ca, server, ["library.example.test", "192.0.2.90"])
    return ca, server


def test_site_certificate_chain_hostname_and_ip(site):
    ca, server = site
    verify(ca / "ca.pem", server / "server.pem", server / "server.key",
           ["localhost", "127.0.0.1", "library.example.test", "192.0.2.90"])
    with pytest.raises(subprocess.CalledProcessError):
        verify(ca / "ca.pem", server / "server.pem", server / "server.key", ["wrong.example.test"])
    with pytest.raises(ssl.SSLError):
        verify(ca / "ca.pem", server / "server.pem", ca / "ca.key", ["localhost"])


def test_tls_clients_enforce_trust_in_real_handshake(site):
    ca, server = site
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(server / "server.pem", server / "server.key")

    def handshake(client, *, reject=False):
        left, right = socket.socketpair()
        with left, right, ThreadPoolExecutor(1) as pool:
            left.settimeout(3)
            right.settimeout(3)

            def send():
                with context.wrap_socket(left, server_side=True) as conn:
                    conn.sendall(b"ok")

            peer = pool.submit(send)
            try:
                with client.wrap_socket(right, server_hostname="library.example.test") as conn:
                    assert conn.recv(2) == b"ok"
            finally:
                right.close()
                # Reddedilen el sıkışması sunucuda da TLS hatası doğurur.
                if reject:
                    with pytest.raises(ssl.SSLError):
                        peer.result(timeout=3)
                else:
                    peer.result(timeout=3)

    trusted = ssl.create_default_context(cafile=str(ca / "ca.pem"))
    handshake(trusted)
    with pytest.raises(ssl.SSLCertVerificationError):
        handshake(ssl.create_default_context(), reject=True)


def test_tls_issuance_preserves_existing_outputs_and_rejects_injected_fields(site, tmp_path):
    ca, server = site
    original = (server / "server.key").read_bytes()
    with pytest.raises(FileExistsError):
        issue(ca, server, ["library.example.test"])
    assert (server / "server.key").read_bytes() == original
    if os.name == "posix":
        assert (ca / "ca.key").stat().st_mode & 0o077 == 0
        assert (server / "server.key").stat().st_mode & 0o077 == 0
    with pytest.raises(ValueError):
        issue(ca, tmp_path / "bad", ["ok\nkeyUsage=keyCertSign"])
    assert not (tmp_path / "bad").exists()


def test_release_uses_committed_allowlist_and_never_overwrites(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)

    git("init")
    included = {"VERSION": "0.4.0\n", "backend/app/main.py": "backend", "frontend/index.html": "staff",
                "gate_controller/main.py": "gate", "scripts/windows/staff.ps1": "setup"}
    excluded = ("backend/.env", "backend/data/library.db", "gate_controller/tests/test_case.py",
                "backend/app/secret.key", "frontend/node_modules/lib.js", "scripts/browser/playwright.config.js")
    for name, contents in {**included, **dict.fromkeys(excluded, "exclude")}.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents)
    git("add", ".")
    git("-c", "user.name=Tests", "-c", "user.email=test@example.test", "commit", "-m", "fixture")
    (repo / "frontend/index.html").write_text("uncommitted")
    archive = tmp_path / "release.zip"
    create_package(repo, "HEAD", archive)
    with ZipFile(archive) as packaged:
        files = {Path(name).as_posix() for name in packaged.namelist() if not name.endswith("/")}
        assert files == {f"SmartLibrary-v0.4.0/{name}" for name in included}
        assert packaged.read("SmartLibrary-v0.4.0/frontend/index.html") == b"staff"
    with pytest.raises(FileExistsError):
        create_package(repo, "HEAD", archive)
