"""Test yardımcıları: PDF'teki API sözleşmesini taklit eden sahte HTTP istemcisi."""
import httpx

EPC1 = "E20000000000000000000001"  # Suç ve Ceza, ödünçte
EPC2 = "E20000000000000000000002"  # 1984, mevcut
UNKNOWN = "E20000000000000000009999"
BOOKS = {EPC1: (1, "Suç ve Ceza"), EPC2: (2, "1984"), "E20000000000000000000003": (3, "Sefiller")}


class FakeResponse:
    def __init__(self, status_code, payload=None, bad_json=False):
        self.status_code = status_code
        self._payload = payload
        self._bad_json = bad_json

    def json(self):
        if self._bad_json:
            raise ValueError("bad json")
        return self._payload


class FakeBackend:
    """ApiClient(config, client=FakeBackend()) şeklinde verilir; httpx.Client.post(path, json=...) taklidi."""

    def __init__(self):
        self.loans = {EPC1}
        self.down = False
        self.force_status = None   # tüm isteklere bu HTTP kodu döner
        self.mutate_verify = None  # verify cevabını bozmak için
        self.events = {}
        self.verify_requests = []
        self.heartbeats = []
        self.paths = []

    def post(self, path, json=None):
        if self.down:
            raise httpx.RequestError("server down")
        self.paths.append(path)
        if self.force_status:
            return FakeResponse(self.force_status, {})
        try:
            if path == "/api/v1/gate/verify":
                return FakeResponse(200, self._verify(json))
            if path == "/api/v1/gate/events":
                return self._event(json)
            if path == "/api/v1/devices/heartbeat":
                json["device_id"], json["reader_mode"]
                self.heartbeats.append(json)
                return FakeResponse(200, {"ok": True})
        except KeyError:  # zorunlu alan eksik -> gerçek sunucu 422 verir
            return FakeResponse(422, {})
        return FakeResponse(404, {})

    def _verify(self, req):
        self.verify_requests.append(req)
        results = []
        for epc in req["rfid_tags"]:
            if epc not in BOOKS:
                results.append({"rfid_epc": epc, "copy_id": None, "book_title": None,
                                "decision": "REVIEW", "reason": "UNKNOWN_TAG"})
            else:
                ok = epc in self.loans
                results.append({"rfid_epc": epc, "copy_id": BOOKS[epc][0], "book_title": BOOKS[epc][1],
                                "decision": "ALLOW" if ok else "DENY",
                                "reason": "ACTIVE_LOAN" if ok else "NOT_BORROWED"})
        decs = [r["decision"] for r in results]
        overall = "DENY" if "DENY" in decs else "REVIEW" if "REVIEW" in decs else "ALLOW"
        resp = {"request_id": req["request_id"], "decision": overall,
                "allowed": overall == "ALLOW", "results": results}
        return self.mutate_verify(resp) if self.mutate_verify else resp

    def _event(self, body):
        for key in ("event_id", "device_id", "rfid_tags", "decision", "reason", "results", "observed_at"):
            body[key]  # eksikse KeyError -> 422
        eid = body["event_id"]
        if eid in self.events:
            if self.events[eid] == body:
                return FakeResponse(200, {"saved": False, "duplicate": True})
            return FakeResponse(409, {})
        self.events[eid] = body
        return FakeResponse(200, {"saved": True, "duplicate": False})

    def close(self):
        pass


class RecordingOutput:
    def __init__(self):
        self.decisions = []

    def show_decision(self, decision):
        self.decisions.append(decision)

    def close(self):
        pass
