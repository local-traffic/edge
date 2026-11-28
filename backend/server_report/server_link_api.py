from dataclasses import asdict

from flask import Flask, jsonify, request

from backend.server_report.report_sender import ServerReportSender
from backend.server_report.server_link import PairingFailure


def register_server_link_routes(app: Flask, server_report_sender: ServerReportSender | None) -> None:
    @app.route("/api/server_link", methods=["GET"])
    def show_server_link():
        if server_report_sender is None:
            return jsonify({"is_reporting_enabled": False})
        server_link = server_report_sender.server_link
        return jsonify(
            {"is_reporting_enabled": True, "is_paired": server_link.is_paired}
            | asdict(server_link.state)
            | {
                "queued_buckets": len(server_report_sender.queued_buckets),
                "late_event_count": server_report_sender.bucket_accumulator.late_event_count,
            }
        )

    @app.route("/api/server_link", methods=["POST"])
    def pair_with_server():
        if server_report_sender is None:
            return jsonify({"error": "server reporting is switched off (--no_server_reporting)"}), 409
        pairing_link = (request.get_json(silent=True) or {}).get("pairing_link", "").strip()
        if not pairing_link:
            return jsonify({"error": "paste the pairing link or code from the website"}), 400
        if server_report_sender.server_link.is_paired:
            return jsonify({"error": "already paired, unpair first"}), 409
        try:
            link_state = server_report_sender.server_link.pair(pairing_link)
        except PairingFailure as pairing_failure:
            return jsonify({"error": str(pairing_failure)}), 400
        return jsonify(asdict(link_state))

    @app.route("/api/server_link", methods=["DELETE"])
    def unpair_from_server():
        if server_report_sender is None:
            return jsonify({"error": "server reporting is switched off"}), 409
        server_report_sender.unpair()
        return jsonify({"status": server_report_sender.server_link.state.status})
