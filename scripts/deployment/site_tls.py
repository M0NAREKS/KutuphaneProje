"""Site CA ve sunucu sertifikası oluşturma ve doğrulama aracı."""

import argparse
import ipaddress
import os
import re
import secrets
import ssl
import subprocess
from contextlib import contextmanager
from pathlib import Path
from shutil import rmtree


def openssl(*args, cwd=None):
    subprocess.run(["openssl", *map(str, args)], cwd=cwd, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=60)


def identity(value):
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        labels = value.split(".")
        if len(value) > 253 or not all(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", part)
                                       for part in labels):
            raise ValueError("Invalid certificate DNS name or IP address") from None
        return "DNS", value
    if ip.is_unspecified or ip.is_multicast or getattr(ip, "scope_id", None):
        raise ValueError("Use a concrete server IP address")
    return "IP", str(ip)


@contextmanager
def new_directory(path):
    old_umask = os.umask(0o077)
    try:
        path.mkdir(mode=0o700)
        try:
            yield path.resolve()
        except BaseException:
            rmtree(path)
            raise
    finally:
        os.umask(old_umask)


def create_ca(destination):
    with new_directory(destination) as out:
        openssl("req", "-x509", "-newkey", "rsa:3072", "-nodes", "-sha256", "-days", "1825",
                "-subj", "/CN=Smart Library Site CA", "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
                "-addext", "keyUsage=critical,keyCertSign,cRLSign", "-out", "ca.pem", "-keyout", "ca.key", cwd=out)


def verify(ca, cert, key, hosts):
    # Anahtarı yazdırmadan eşleşmeyi doğrula.
    ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).load_cert_chain(cert, key)
    for host in hosts:
        kind, value = identity(host)
        option = "-verify_ip" if kind == "IP" else "-verify_hostname"
        openssl("verify", "-CAfile", ca, "-no-CApath", "-no-CAstore", "-untrusted", cert,
                "-purpose", "sslserver", option, value, cert)


def issue(ca_directory, destination, site_hosts):
    hosts = list(dict.fromkeys(["127.0.0.1", "localhost", *site_hosts]))
    alt_names = ",".join(f"{kind}:{value}" for kind, value in map(identity, hosts))
    ca = ca_directory.resolve(strict=True)
    with new_directory(destination) as out:
        extensions = out / "server.ext"
        extensions.write_text(
            "basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\n"
            f"extendedKeyUsage=serverAuth\nsubjectAltName={alt_names}\n", encoding="ascii",
        )
        openssl("req", "-new", "-newkey", "rsa:2048", "-nodes", "-sha256",
                "-subj", "/CN=Smart Library Server", "-out", "server.csr", "-keyout", "server.key", cwd=out)
        openssl("x509", "-req", "-in", "server.csr", "-CA", ca / "ca.pem", "-CAkey", ca / "ca.key",
                "-set_serial", "0x" + secrets.token_hex(16), "-days", "365", "-sha256",
                "-extfile", "server.ext", "-out", "server.pem", cwd=out)
        verify(ca / "ca.pem", out / "server.pem", out / "server.key", hosts)
        extensions.unlink()
        (out / "server.csr").unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    ca = commands.add_parser("create-ca")
    ca.add_argument("destination", type=Path)
    server = commands.add_parser("issue")
    server.add_argument("ca_directory", type=Path)
    server.add_argument("destination", type=Path)
    server.add_argument("--host", action="append", required=True)
    check = commands.add_parser("verify")
    check.add_argument("ca", type=Path)
    check.add_argument("certificate", type=Path)
    check.add_argument("key", type=Path)
    check.add_argument("--host", action="append", required=True)
    args = parser.parse_args()
    try:
        if args.command == "create-ca":
            create_ca(args.destination)
        elif args.command == "issue":
            issue(args.ca_directory, args.destination, args.host)
        else:
            verify(args.ca, args.certificate, args.key, args.host)
    except subprocess.CalledProcessError as exc:
        parser.exit(1, f"OpenSSL failed: {exc.stderr.decode(errors='replace').strip()}\n")
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"TLS operation failed: {exc}\n")
    print(f"TLS {args.command} complete")


if __name__ == "__main__":
    main()
