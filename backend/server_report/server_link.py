import hashlib
import json
import os
import subprocess
import tomllib
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

import requests
import yaml

DEFAULT_SERVER_URL = "https://localtraffic.live"
PAIRING_URL_SCHEMES = {"http", "https"}
REPORT_FORMAT = "report/1.0"
REQUEST_TIMEOUT_S = 20
REPO_ROOT = Path(__file__).resolve().parents[2]
EDGE_ONLY_ZONE_FIELDS = {"id", "store_picture"}
# polygon zones stay local until their reporting (dwell time, occupancy) is designed
REPORTED_ZONE_TYPES = {"line"}
# road users by name; every other COCO class is reported as UNKNOWN_CLASS (tests/server_contract/reported_classes.json)
ROAD_USER_CLASSES = ("bicycle", "bus", "car", "dog", "motorcycle", "person", "train", "truck")
UNKNOWN_CLASS = "unknown"
REPORTED_CLASSES = (*ROAD_USER_CLASSES, UNKNOWN_CLASS)
STATUS_BY_HTTP_ERROR = {401: "not_paired", 403: "revoked", 410: "update_needed"}


class ServerLinkStatus:
    NOT_PAIRED = "not_paired"
    ACTIVE = "active"
    REVOKED = "revoked"
    UPDATE_NEEDED = "update_needed"


class PairingFailure(Exception):
    pass


class ServerUnreachable(Exception):
    pass


@dataclass
class ServerLinkState:
    status: str = ServerLinkStatus.NOT_PAIRED
    server_url: str = ""
    device_id: str = ""
    device_name: str = ""
    owner_name: str = ""
    paired_at: str = ""
    last_sent_at: str = ""
    last_error: str = ""
    notice: str = ""


@dataclass
class ServerAnswer:
    status_code: int
    answer_body: dict


def format_utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


@lru_cache(maxsize=1)
def edge_software_version() -> dict:
    version = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())["project"]["version"]
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, timeout=5
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        commit = ""
    return {"version": version, "commit": commit or None}


def is_clock_ntp_synced() -> bool | None:
    try:
        timedatectl_output = subprocess.run(
            ["timedatectl", "show", "-p", "NTPSynchronized", "--value"], capture_output=True, text=True, timeout=5
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return {"yes": True, "no": False}.get(timedatectl_output)


def parse_pairing_input(pairing_input: str) -> tuple[str, str]:
    """A pairing link `<server>/pair/<code>` gives server and code; a bare code uses the default server."""
    pairing_input = pairing_input.strip()
    if "://" not in pairing_input:
        return DEFAULT_SERVER_URL, pairing_input
    link_parts = urlsplit(pairing_input)
    server_path, _, pairing_code = link_parts.path.rstrip("/").rpartition("/pair/")
    return f"{link_parts.scheme}://{link_parts.netloc}{server_path}", pairing_code


def reported_class_of(class_name: str) -> str:
    return class_name if class_name in ROAD_USER_CLASSES else UNKNOWN_CLASS


def reported_trigger_classes(trigger_classes: list[str] | None) -> list[str]:
    """A zone counting all classes reports all reported classes, unknown included."""
    if trigger_classes is None:
        return list(REPORTED_CLASSES)
    named_classes = {reported_class_of(class_name) for class_name in trigger_classes}
    return [class_name for class_name in REPORTED_CLASSES if class_name in named_classes]


def build_zone_set(zones_config: list[dict], frame_width: int, frame_height: int) -> dict:
    reported_zones = [
        {field_name: value for field_name, value in zone.items() if field_name not in EDGE_ONLY_ZONE_FIELDS}
        | {"trigger_classes": reported_trigger_classes(zone.get("trigger_classes"))}
        for zone in sorted(zones_config, key=lambda zone: zone["name"])
        if zone["type"] in REPORTED_ZONE_TYPES
    ]
    return {"frame": {"width": frame_width, "height": frame_height}, "zones": reported_zones}


def hash_zone_set(zone_set: dict) -> str:
    canonical_zone_set = json.dumps(zone_set, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(canonical_zone_set.encode()).hexdigest()


def write_device_token(token_path: Path, device_token: str) -> None:
    token_path.unlink(missing_ok=True)
    token_file_descriptor = os.open(token_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(token_file_descriptor, "w") as token_file:
        token_file.write(device_token)


def describe_rejection(answer_body: dict, status_code: int) -> str:
    return f"{answer_body.get('error', status_code)}: {answer_body.get('message', '')}".strip()


class ServerLink:
    """The device's pairing with a localtraffic.live server: device token, device id and the report requests."""

    def __init__(self, config_dir, http_session: requests.Session | None = None):
        self.state_path = Path(config_dir) / "server_link.yaml"
        self.token_path = Path(config_dir) / "device_token"
        self.http_session = http_session or requests.Session()
        self.state = self._load_state()

    @property
    def is_paired(self) -> bool:
        return bool(self.state.device_id) and self.token_path.exists()

    def _load_state(self) -> ServerLinkState:
        if not self.state_path.exists():
            return ServerLinkState()
        return ServerLinkState(**(yaml.safe_load(self.state_path.read_text()) or {}))

    def _save_state(self) -> None:
        self.state_path.write_text(yaml.safe_dump(asdict(self.state)))

    def _post(self, url: str, body_bytes: bytes, request_headers: dict) -> ServerAnswer:
        try:
            http_response = self.http_session.post(
                url, data=body_bytes, headers=request_headers, timeout=REQUEST_TIMEOUT_S, allow_redirects=False
            )
        except requests.RequestException as network_error:
            raise ServerUnreachable(str(network_error)) from network_error
        try:
            answer_body = http_response.json()
        except ValueError:
            answer_body = {}
        return ServerAnswer(http_response.status_code, answer_body if isinstance(answer_body, dict) else {})

    def pair(self, pairing_input: str) -> ServerLinkState:
        server_url, pairing_code = parse_pairing_input(pairing_input)
        if urlsplit(server_url).scheme not in PAIRING_URL_SCHEMES:
            raise PairingFailure("the server address must start with http:// or https://")
        body_bytes = json.dumps(self._build_envelope() | {"pairing_code": pairing_code}).encode()
        try:
            pair_answer = self._post(
                f"{server_url}/api/report/v1/pair", body_bytes, {"Content-Type": "application/json"}
            )
        except ServerUnreachable as unreachable:
            raise PairingFailure(f"server not reachable: {unreachable}") from unreachable
        if pair_answer.status_code != 200:
            raise PairingFailure(pair_answer.answer_body.get("message") or f"server answered {pair_answer.status_code}")
        write_device_token(self.token_path, pair_answer.answer_body["device_token"])
        self.state = ServerLinkState(
            status=ServerLinkStatus.ACTIVE,
            server_url=server_url,
            device_id=pair_answer.answer_body["device_id"],
            device_name=pair_answer.answer_body.get("device_name", ""),
            owner_name=pair_answer.answer_body.get("owner_name", ""),
            paired_at=format_utc_now(),
        )
        self._save_state()
        return self.state

    def unpair(self) -> None:
        if self.is_paired:
            try:
                self.post_report("unpair", {})
            except ServerUnreachable:
                pass
        self.token_path.unlink(missing_ok=True)
        self.state_path.unlink(missing_ok=True)
        self.state = ServerLinkState()

    def _build_envelope(self) -> dict:
        return {
            "format": REPORT_FORMAT,
            "sent_at": format_utc_now(),
            "software": edge_software_version(),
            "clock": {"is_ntp_synced": is_clock_ntp_synced()},
        }

    def _record_answer(self, server_answer: ServerAnswer) -> None:
        if server_answer.status_code == 200:
            self.state.status = ServerLinkStatus.ACTIVE
            self.state.last_sent_at = format_utc_now()
            self.state.last_error = ""
            self.state.notice = server_answer.answer_body.get("notice") or ""
        else:
            self.state.last_error = describe_rejection(server_answer.answer_body, server_answer.status_code)
            self.state.status = STATUS_BY_HTTP_ERROR.get(server_answer.status_code, self.state.status)
        self._save_state()

    def _send_authorized(self, endpoint: str, body_bytes: bytes, extra_headers: dict) -> ServerAnswer:
        authorized_headers = extra_headers | {"Authorization": f"Bearer {self.token_path.read_text()}"}
        try:
            server_answer = self._post(
                f"{self.state.server_url}/api/report/v1/{endpoint}", body_bytes, authorized_headers
            )
        except ServerUnreachable as unreachable:
            self.state.last_error = f"server not reachable: {unreachable}"
            self._save_state()
            raise
        self._record_answer(server_answer)
        return server_answer

    def post_report(self, endpoint: str, report_fields: dict) -> ServerAnswer:
        body_bytes = json.dumps(self._build_envelope() | report_fields).encode()
        return self._send_authorized(endpoint, body_bytes, {"Content-Type": "application/json"})

    def post_snapshot(self, jpeg_bytes: bytes, captured_at: str, zone_set_hash: str) -> ServerAnswer:
        snapshot_headers = {
            "Content-Type": "image/jpeg",
            "X-Report-Format": REPORT_FORMAT,
            "X-Captured-At": captured_at,
            "X-Zone-Set-Hash": zone_set_hash,
            "X-Software-Version": edge_software_version()["version"],
        }
        return self._send_authorized("snapshots", jpeg_bytes, snapshot_headers)
