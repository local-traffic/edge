import json
import os
import re
import socket
import subprocess
import tempfile

from flask import Flask, jsonify, request

TAILSCALE_TIMEOUT_S = 60
AUTH_KEY_PATTERN = re.compile(r"tskey-[A-Za-z0-9-]{1,200}")


def run_tailscale_command(tailscale_arguments: list[str]) -> tuple[int, str]:
    completed_command = subprocess.run(
        ["tailscale", *tailscale_arguments], capture_output=True, text=True, timeout=TAILSCALE_TIMEOUT_S
    )
    return completed_command.returncode, completed_command.stdout + completed_command.stderr


class TailscaleCli:
    """Joins the tailnet whose auth key the device owner pastes; the key never appears in a process list."""

    def __init__(self, run_command=run_tailscale_command):
        self.run_command = run_command

    def read_status(self) -> dict:
        try:
            exit_code, status_output = self.run_command(["status", "--json"])
        except (FileNotFoundError, subprocess.SubprocessError):
            return {"is_installed": False}
        tailscale_status = json.loads(status_output) if exit_code == 0 and status_output.strip() else {}
        own_node = tailscale_status.get("Self") or {}
        return {
            "is_installed": True,
            "is_connected": tailscale_status.get("BackendState") == "Running",
            "tailnet": (tailscale_status.get("CurrentTailnet") or {}).get("Name", ""),
            "ip": (own_node.get("TailscaleIPs") or [""])[0],
            "hostname": own_node.get("HostName", ""),
        }

    def connect(self, auth_key: str) -> tuple[bool, str]:
        auth_key_descriptor, auth_key_path = tempfile.mkstemp(prefix="tailscale-key-")
        try:
            with os.fdopen(auth_key_descriptor, "w") as auth_key_file:
                auth_key_file.write(auth_key)
            exit_code, command_output = self.run_command(
                ["up", f"--auth-key=file:{auth_key_path}", f"--hostname={socket.gethostname()}"]
            )
        finally:
            os.unlink(auth_key_path)
        return exit_code == 0, command_output

    def disconnect(self) -> tuple[bool, str]:
        exit_code, command_output = self.run_command(["logout"])
        return exit_code == 0, command_output


def register_tailscale_routes(app: Flask, tailscale_cli: TailscaleCli) -> None:
    @app.route("/api/tailscale", methods=["GET"])
    def show_tailscale_status():
        return jsonify(tailscale_cli.read_status())

    @app.route("/api/tailscale", methods=["POST"])
    def connect_tailscale():
        auth_key = (request.get_json(silent=True) or {}).get("auth_key", "").strip()
        if not AUTH_KEY_PATTERN.fullmatch(auth_key):
            return jsonify({"error": "paste a Tailscale auth key (starts with tskey-)"}), 400
        is_connected, command_output = tailscale_cli.connect(auth_key)
        if not is_connected:
            return jsonify({"error": f"tailscale up failed: {command_output.strip()}"}), 400
        return jsonify(tailscale_cli.read_status())

    @app.route("/api/tailscale", methods=["DELETE"])
    def disconnect_tailscale():
        is_disconnected, command_output = tailscale_cli.disconnect()
        if not is_disconnected:
            return jsonify({"error": f"tailscale logout failed: {command_output.strip()}"}), 400
        return jsonify(tailscale_cli.read_status())
