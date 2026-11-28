import json
import stat
from pathlib import Path

import pytest
from flask import Flask

from backend.tailscale_access import TailscaleCli, register_tailscale_routes


class RecordedTailscale:
    """Answers tailscale CLI calls like a connected (or missing) tailscale install."""

    def __init__(self, is_installed=True, status_json=None, up_exit_code=0):
        self.is_installed = is_installed
        self.status_json = status_json or {"BackendState": "Running", "Self": {"HostName": "rpi", "TailscaleIPs": ["100.64.0.7"]}, "CurrentTailnet": {"Name": "kodanska.ts.net"}}
        self.up_exit_code = up_exit_code
        self.calls: list[list[str]] = []
        self.auth_key_file_text = None
        self.auth_key_file_mode = None

    def run(self, tailscale_arguments: list[str]) -> tuple[int, str]:
        if not self.is_installed:
            raise FileNotFoundError("tailscale")
        self.calls.append(tailscale_arguments)
        if tailscale_arguments[0] == "status":
            return 0, json.dumps(self.status_json)
        auth_key_arguments = [argument for argument in tailscale_arguments if argument.startswith("--auth-key=file:")]
        if auth_key_arguments:
            auth_key_path = Path(auth_key_arguments[0].removeprefix("--auth-key=file:"))
            self.auth_key_file_text = auth_key_path.read_text()
            self.auth_key_file_mode = stat.S_IMODE(auth_key_path.stat().st_mode)
        return self.up_exit_code, "" if self.up_exit_code == 0 else "invalid key"


def tailscale_client(recorded_tailscale):
    app = Flask(__name__)
    register_tailscale_routes(app, TailscaleCli(run_command=recorded_tailscale.run))
    return app.test_client()


def test_status_shows_connection_tailnet_and_address():
    status = tailscale_client(RecordedTailscale()).get("/api/tailscale").get_json()

    assert status == {
        "is_installed": True,
        "is_connected": True,
        "tailnet": "kodanska.ts.net",
        "ip": "100.64.0.7",
        "hostname": "rpi",
    }


def test_status_without_tailscale_installed():
    assert tailscale_client(RecordedTailscale(is_installed=False)).get("/api/tailscale").get_json() == {"is_installed": False}


def test_connect_passes_the_key_as_a_private_file_never_as_an_argument():
    recorded_tailscale = RecordedTailscale()

    connect_response = tailscale_client(recorded_tailscale).post("/api/tailscale", json={"auth_key": "tskey-auth-secret"})

    assert connect_response.status_code == 200
    up_call = next(call for call in recorded_tailscale.calls if call[0] == "up")
    assert not any("tskey-auth-secret" in argument for argument in up_call)
    assert recorded_tailscale.auth_key_file_text == "tskey-auth-secret"
    assert recorded_tailscale.auth_key_file_mode == 0o600


def test_rejected_key_is_reported():
    connect_response = tailscale_client(RecordedTailscale(up_exit_code=1)).post("/api/tailscale", json={"auth_key": "tskey-x"})

    assert connect_response.status_code == 400
    assert "invalid key" in connect_response.get_json()["error"]


@pytest.mark.parametrize("bad_key", ["", "not-a-key", "tskey-with space", "tskey-" + "x" * 300])
def test_malformed_auth_key_is_refused_before_running_tailscale(bad_key):
    recorded_tailscale = RecordedTailscale()

    connect_response = tailscale_client(recorded_tailscale).post("/api/tailscale", json={"auth_key": bad_key})

    assert connect_response.status_code == 400
    assert recorded_tailscale.calls == []


def test_disconnect_logs_out():
    recorded_tailscale = RecordedTailscale()

    assert tailscale_client(recorded_tailscale).delete("/api/tailscale").status_code == 200
    assert ["logout"] in recorded_tailscale.calls
