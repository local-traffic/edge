import json
from dataclasses import dataclass, field

import requests

DEVICE_TOKEN = "fake-device-token-0123456789abcdefghijklmnopq"


@dataclass
class ReceivedReport:
    endpoint: str
    headers: dict
    body_bytes: bytes

    @property
    def report_body(self) -> dict:
        return json.loads(self.body_bytes)


@dataclass
class FakeReportServer(requests.adapters.BaseAdapter):
    """Stands in for the localtraffic.live reporting API: checks the device token and the zone set rules of buckets
    requests (RPT-ZON-3, RPT-BKT-5), answers with queued responses."""

    base_url: str = "https://localtraffic.test"
    received_reports: list[ReceivedReport] = field(default_factory=list)
    queued_answers: dict[str, list[tuple[int, dict]]] = field(default_factory=dict)
    stored_activations: set[tuple[str, str]] = field(default_factory=set)

    def __post_init__(self):
        super().__init__()

    def answer_next(self, endpoint: str, http_status: int, answer_body: dict) -> None:
        self.queued_answers.setdefault(endpoint, []).append((http_status, answer_body))

    def default_answer(self, endpoint: str, report: ReceivedReport) -> tuple[int, dict]:
        if endpoint == "pair":
            return 200, {
                "device_id": "dev_00000000000000aa", "device_token": DEVICE_TOKEN, "device_name": "Window",
                "owner_name": "Jana N.", "server_time": "x",
            }
        if report.headers.get("Authorization") != f"Bearer {DEVICE_TOKEN}":
            return 401, {"error": "bad_token", "message": "device token missing or not known"}
        if endpoint == "buckets":
            return self.receive_buckets(report.report_body)
        return 200, {"stored": True, "notice": None, "device_status": "active"}

    def receive_buckets(self, buckets_body: dict) -> tuple[int, dict]:
        new_activations = set(self.stored_activations)
        for zone_set in buckets_body.get("zone_sets", []):
            activation = (zone_set["zone_set_hash"], zone_set["active_from"])
            if activation in new_activations:
                continue
            if new_activations and zone_set["active_from"] <= max(active_from for _, active_from in new_activations):
                return 409, {"error": "zone_set_out_of_order", "message": "active_from is not after the latest"}
            new_activations.add(activation)
        known_hashes = {zone_set_hash for zone_set_hash, _ in new_activations}
        if any(bucket["zone_set_hash"] not in known_hashes for bucket in buckets_body["buckets"]):
            return 409, {"error": "unknown_zone_set", "message": "send the zone set in zone_sets"}
        self.stored_activations = new_activations
        return 200, {"accepted": len(buckets_body["buckets"]), "duplicates": 0, "conflicts": 0, "notice": None}

    def send(self, prepared_request, **send_options):
        endpoint = prepared_request.url.rsplit("/", 1)[-1]
        report = ReceivedReport(endpoint, dict(prepared_request.headers), prepared_request.body or b"")
        self.received_reports.append(report)
        queued = self.queued_answers.get(endpoint)
        http_status, answer_body = queued.pop(0) if queued else self.default_answer(endpoint, report)
        response = requests.Response()
        response.status_code = http_status
        response._content = json.dumps(answer_body).encode()
        response.headers["Content-Type"] = "application/json"
        response.url = prepared_request.url
        response.request = prepared_request
        return response

    def close(self):
        pass

    def session(self) -> requests.Session:
        http_session = requests.Session()
        http_session.mount(self.base_url, self)
        return http_session

    def reports_to(self, endpoint: str) -> list[ReceivedReport]:
        return [report for report in self.received_reports if report.endpoint == endpoint]
