import os
from collections import deque
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import Mock

import pytest

from gate_controller.main import run_read_loop
from gate_controller.readers.base_reader import OversizedScanError, ReaderDisconnected
from gate_controller.readers.transport_reader import HexLineParser, HexReportParser, TransportReader
from gate_controller.readers.usb_transport import HIDTransport, SerialTransport, build_usb_reader
from gate_controller.services.tag_filter import TagFilter


def fake_transport(*chunks):
    transport = Mock()
    transport.read.side_effect = chunks
    return transport


def test_fragmented_and_duplicate_lines_reach_existing_filter_unchanged():
    transport = fake_transport(b"00a", None, b"b\r\n00AB\nABCD\n")
    reader = TransportReader(lambda: transport, HexLineParser())
    assert reader.read_tags() == reader.read_tags() == []
    readings = reader.read_tags()
    assert readings == ["00AB", "00AB", "ABCD"]
    detector = TagFilter(batch_window_ms=0)
    for epc in readings:
        detector.add_tag(epc, 0)
    assert detector.flush_ready_batch(0) == ["00AB", "ABCD"]
    reader.close()
    transport.close.assert_called_once()


@pytest.mark.parametrize("bad", [b"\n", b"NOTHEX\n", b"\xff\n", b"FF\t\n", b"A" * 258])
def test_malformed_and_oversized_lines_never_emit_partial_epcs(bad):
    parser = HexLineParser()
    with pytest.raises(OversizedScanError):
        parser.feed(b"ABCD\n" + bad)
    recovery = b"AB\n" if bad.endswith(b"\n") else b"\nAB\n"
    assert parser.feed(recovery) == ["AB"]


def test_disconnection_resets_partial_line_and_reconnects(monkeypatch, caplog):
    old = fake_transport(b"AB", OSError("detached"))
    new = fake_transport(b"CD\n")
    connect = Mock(side_effect=[old, new])
    clock = Mock(return_value=1.0)
    monkeypatch.setattr("gate_controller.readers.transport_reader.time.monotonic", clock)
    reader = TransportReader(connect, HexLineParser(), retry_seconds=2)
    assert reader.read_tags(0) == []
    with pytest.raises(ReaderDisconnected):
        reader.read_tags(0)
    assert reader.read_tags(0) == []
    assert connect.call_count == 1
    clock.return_value = 3
    assert reader.read_tags(0) == ["CD"]
    old.close.assert_called_once()
    assert "hardware=rfid state=disconnected" in caplog.text
    reader.close()
    new.close.assert_called_once()


def test_gate_discards_disconnected_batch_without_suppressing_the_next_scan(monkeypatch):
    pending = deque([["AB"], ReaderDisconnected(), ["AB", "AB"], None])
    reader = Mock()

    def read(**kwargs):
        item = pending.popleft()
        if isinstance(item, Exception):
            raise item
        return item

    reader.read_tags.side_effect = read
    monkeypatch.setattr("gate_controller.main.time.monotonic", lambda: 0)
    service = Mock()
    run_read_loop(reader, service, TagFilter())
    service.process_tags.assert_called_once_with(["AB"])


def test_hid_preserves_report_boundary_and_refuses_padding():
    read, write = os.pipe()

    @contextmanager
    def source():
        try:
            yield read
        finally:
            os.close(read)

    transport = HIDTransport(source())
    parser = HexReportParser()
    try:
        assert transport.read(0) is None
        os.write(write, b"00aa")
        assert parser.feed(transport.read(0.1)) == ["00AA"]
        os.write(write, b"00aa\0")
        with pytest.raises(OversizedScanError):
            parser.feed(transport.read(0.1))
        os.close(write)
        write = None
        with pytest.raises(OSError, match="disconnected"):
            transport.read(0.1)
    finally:
        transport.close()
        if write is not None:
            os.close(write)


@pytest.mark.skipif(os.name != "posix", reason="POSIX pseudo-terminal")
def test_serial_transport_reads_from_pty_without_a_device():
    master, slave = os.openpty()
    metadata = os.fstat(slave)
    major_minor = f"{os.major(metadata.st_rdev)}:{os.minor(metadata.st_rdev)}"
    port = SerialTransport(Path(os.ttyname(slave)), major_minor,
                           {"baudrate": 9600, "bytesize": 8, "parity": "N", "stopbits": 1})
    try:
        assert port.read(0.02) is None
        os.write(master, b"12aB\r\n")
        assert HexLineParser().feed(port.read(0.1)) == ["12AB"]
        os.close(master)
        master = None
        with pytest.raises(OSError):
            port.read(0.1)
    finally:
        port.close()
        os.close(slave)
        if master is not None:
            os.close(master)


def test_real_configuration_is_explicit_and_rechecks_identity(monkeypatch):
    with pytest.raises(ValueError):
        build_usb_reader({})
    env = {"RFID_TRANSPORT": "hid", "RFID_PARSER": "hex-report", "RFID_USB_DEVICE": "1-4",
           "RFID_USB_INTERFACE": "1.0", "RFID_USB_VID_PID": "1234:5678"}
    discovery = [{"device": "1-4", "vid": "1234", "pid": "0000", "interfaces": []}]
    monkeypatch.setattr("gate_controller.readers.usb_transport.discover", lambda: discovery)
    open_device = Mock()
    monkeypatch.setattr("gate_controller.readers.usb_transport.open_read_only", open_device)
    reader = build_usb_reader(env)
    with pytest.raises(ReaderDisconnected):
        reader.read_tags(0)
    open_device.assert_not_called()
    with pytest.raises(ValueError, match="RFID_SERIAL_BAUD"):
        build_usb_reader({**env, "RFID_TRANSPORT": "serial", "RFID_PARSER": "hex-lines"})


@pytest.mark.skipif(os.name != "posix", reason="Pi/Linux process signal semantics")
def test_real_gate_without_reader_stays_alive_then_shuts_down(tmp_path):
    import signal
    import subprocess
    import sys
    import time

    log = tmp_path / "gate.log"
    env = dict(os.environ, READER_MODE="REAL", OUTPUT_MODE="MOCK", RFID_TRANSPORT="hid",
               RFID_PARSER="hex-report", RFID_USB_DEVICE="777-99", RFID_USB_INTERFACE="1.0",
               RFID_USB_VID_PID="ffff:ffff", DEVICE_ID="GATE_TEST", DEVICE_API_KEY="test-local-key",
               API_BASE_URL="http://127.0.0.1:1", TLS_CA_FILE="", EVENT_QUEUE_PATH=str(tmp_path / "queue.db"),
               LOG_PATH=str(log), HTTP_TIMEOUT_SECONDS="0.1")
    with subprocess.Popen(
        [sys.executable, "-m", "gate_controller.main"],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
    ) as process:
        try:
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                if log.exists() and "hardware=rfid state=disconnected" in log.read_text():
                    break
                assert process.poll() is None
                time.sleep(0.03)
            else:
                pytest.fail("Missing-reader status was not logged")
            assert process.poll() is None
            process.send_signal(signal.SIGTERM)
            assert process.wait(timeout=3) == 0
        finally:
            if process.poll() is None:
                process.kill()
