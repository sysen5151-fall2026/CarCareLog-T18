"""Exercise IO.CTX.O7 with in-memory HTTP messages and temporary SQLite storage."""
from contextlib import redirect_stderr
from io import BytesIO, StringIO
import json
from types import SimpleNamespace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from backend import app, knowledge, operator_events, recovery


def request(method, path, payload=None):
    """Drive the production HTTP handler with a local byte stream."""
    body = json.dumps(payload).encode() if payload is not None else b""
    incoming = BytesIO((
        f"{method} {path} HTTP/1.0\r\nHost: localhost:8000\r\n"
        f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n"
    ).encode() + body)
    outgoing = BytesIO()
    connection = SimpleNamespace(makefile=lambda *args: incoming, sendall=outgoing.write)
    app.Handler(connection, ("127.0.0.1", 1), SimpleNamespace(server_port=8000))
    headers, data = outgoing.getvalue().split(b"\r\n\r\n", 1)
    return int(headers.split()[1]), json.loads(data)


class OperatorEvents(unittest.TestCase):
    def test_request_failures_report_no_owner_data(self):
        output = StringIO()
        with TemporaryDirectory() as folder, patch.object(app, "DB_PATH", Path(folder) / "test.db"), redirect_stderr(output):
            app.init_db()
            status, vehicle = request("POST", "/api/vehicles", {"name": "PRIVATE_NAME", "mileage": 1})
            self.assertEqual(status, 201)
            self.assertEqual(request("GET", "/api/dashboard?vehicle_id=PRIVATE_QUERY")[0], 400)
            body = {"vehicle_id": vehicle["id"], "receipt_text": "PRIVATE_RECEIPT"}
            with patch.dict("os.environ", CARCARE_OLLAMA_MODEL=""):
                self.assertEqual(request("POST", "/api/receipt-draft", body)[0], 503)
            with patch.dict("os.environ", CARCARE_OLLAMA_MODEL="local"), patch.object(
                    app, "draft_receipt", side_effect=app.ReceiptRuntimeUnavailable("PRIVATE_FAILURE")):
                self.assertEqual(request("POST", "/api/receipt-draft", body)[0], 503)
            with patch.object(app.Handler, "dispatch", side_effect=RuntimeError("PRIVATE_ERROR")):
                self.assertEqual(request("GET", "/api/vehicles")[0], 500)
            self.assertEqual(request("GET", f"/api/dashboard?vehicle_id={vehicle['id']}")[1]["records"], [])
        lines = output.getvalue()
        self.assertIn("O7 ai.disabled", lines)
        self.assertIn("O7 ai.receipt_failed", lines)
        self.assertIn("O7 service.error", lines)
        self.assertNotIn("PRIVATE", lines)
        self.assertNotIn("/api/", lines)

    def test_keyword_failure_is_distinct_from_no_suggestions(self):
        output = StringIO()
        with redirect_stderr(output), patch.object(knowledge.receipt_runtime, "_call_runtime") as call:
            call.return_value = {"response": '{"terms":[]}'}
            self.assertEqual(knowledge._alternate_terms("PRIVATE_QUESTION", "local"), set())
            self.assertEqual(output.getvalue(), "")
            call.side_effect = OSError("PRIVATE_ERROR")
            self.assertEqual(knowledge._alternate_terms("PRIVATE_QUESTION", "local"), set())
        self.assertIn("O7 ai.lookup_failed", output.getvalue())
        self.assertNotIn("PRIVATE", output.getvalue())

    def test_backup_and_recovery_outcomes(self):
        output = StringIO()
        with TemporaryDirectory() as folder, redirect_stderr(output):
            ledger = Path(folder) / "PRIVATE_LEDGER.sqlite3"
            app.init_db(ledger)
            with recovery.RecoveryManager.for_ledger(ledger) as manager:
                generation = manager.snapshot()
                with patch.object(recovery, "copy_database", side_effect=OSError("PRIVATE_DISK")):
                    with self.assertRaises(OSError):
                        manager.snapshot()
                ledger.unlink()
                manager.recover()
                self.assertTrue(ledger.is_file())
                (generation / "ledger.sqlite3").write_bytes(b"bad")
                ledger.unlink()
                with self.assertRaises(recovery.RecoveryError):
                    manager.recover()
            lines = output.getvalue()
            for event in ("backup.published", "backup.failed", "recovery.restored", "recovery.failed"):
                self.assertEqual(lines.count("O7 " + event), 1)
            self.assertNotIn("PRIVATE", lines)
            self.assertNotIn(folder, lines)

    def test_closed_terminal_and_unknown_event(self):
        output = StringIO()
        with redirect_stderr(output):
            operator_events.report("PRIVATE")
            self.assertEqual(output.getvalue(), "")
            output.close()
            operator_events.report("service.ready")
