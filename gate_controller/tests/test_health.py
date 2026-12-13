import json

from gate_controller.health import STATUS_FORMAT, GateMonitor, read_report
from gate_controller.services.api_client import ApiUnavailableError
from gate_controller.services.heartbeat import HeartbeatWorker
from gate_controller.storage.event_queue import EventQueue


def test_local_status_and_queue_are_aggregated_without_payload(tmp_path):
    queue = EventQueue(tmp_path / "queue.sqlite3")
    queue.enqueue({"event_id": "pending-one", "private": "private-test-value"})
    queue.save_failed({"event_id": "failed-one", "private": "private-test-value"}, "private-test-error")

    path = tmp_path / "status.json"
    monitor = GateMonitor(path, "REAL", "gpio", queue.health_counts)
    monitor.set_reader("disconnected")
    monitor.set_gpio("unavailable")
    monitor.record_heartbeat("healthy", "healthy")
    report = read_report(path, max_age=30)
    assert report == {
        "state": "unavailable",
        "health": {
            "reader": "disconnected", "gpio": "unavailable", "backend": "healthy", "heartbeat": "healthy",
            "queue": "degraded", "output_mode": "gpio", "pending": 1, "failed": 1,
        },
    }
    assert "private-test" not in path.read_text()
    monitor.publish(running=False)
    assert read_report(path, max_age=30) == {"state": "disconnected", "health": None}


def test_heartbeat_failure_and_recovery_remain_observable_with_unchanged_api_operation(tmp_path):
    monitor = GateMonitor(tmp_path / "status.json", "MOCK", "mock", lambda: (0, 0))
    reports = []

    class API:
        def send_heartbeat(self, health):
            reports.append(health)
            if len(reports) == 1:
                raise ApiUnavailableError("timeout")
            worker._stop_event.set()

    worker = HeartbeatWorker(API(), 0, monitor)
    worker._run()
    assert reports[0]["heartbeat"] == "unknown"
    assert reports[1]["heartbeat"] == "unavailable"
    assert reports[1]["backend"] == "disconnected"
    assert read_report(monitor.path, max_age=30)["state"] == "healthy"


def test_status_reader_rejects_bad_or_stale_reports(tmp_path):
    path = tmp_path / "status.json"
    assert read_report(path, max_age=30) == {"state": "unavailable", "health": None}
    path.write_text(json.dumps({"running": True, "observed_at": 0, "health": "private-test"}))
    assert read_report(path, max_age=30) == {"state": "unavailable", "health": None}
    path.unlink()
    monitor = GateMonitor(path, "MOCK", "mock", lambda: (0, 0))
    monitor.publish()
    assert read_report(path, max_age=0) == {"state": "disconnected", "health": None}


def test_status_file_write_errors_do_not_stop_heartbeat(tmp_path):
    unreachable = tmp_path / "status.json"
    unreachable.mkdir()
    monitor = GateMonitor(unreachable, "MOCK", "mock", lambda: (0, 0))
    monitor.record_heartbeat("healthy", "healthy")
    assert monitor.snapshot()["heartbeat"] == "healthy"
    assert list(tmp_path.iterdir()) == [unreachable]


def test_status_publisher_never_replaces_unrelated_files(tmp_path):
    settings = tmp_path / ".env"
    settings.write_text("DEVICE_API_KEY=private-test-value")
    monitor = GateMonitor(settings, "MOCK", "mock", lambda: (0, 0))
    monitor.publish()
    assert settings.read_text() == "DEVICE_API_KEY=private-test-value"
    assert read_report(settings, max_age=30) == {"state": "unavailable", "health": None}

    status = tmp_path / "status.json"
    monitor = GateMonitor(status, "MOCK", "mock", lambda: (0, 0))
    monitor.publish()
    monitor.record_heartbeat("healthy", "healthy")
    assert json.loads(status.read_text())["format"] == STATUS_FORMAT
    assert read_report(status, max_age=30)["state"] == "healthy"
