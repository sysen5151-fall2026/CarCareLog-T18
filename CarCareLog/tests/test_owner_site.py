"""Exercise account isolation over the same HTTP entry point used by the browser."""
import hashlib
import json
import os
import platform
import re
import socket
import sqlite3
import threading
import time
import unittest
from contextlib import closing
from datetime import datetime, timezone
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend import owner_site, receipt_runtime


class OwnerSiteTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.start_site()
        self.addCleanup(self.stop)
        self.password = "test-only passphrase"

    def start_site(self):
        self.server = owner_site.make_server(0, self.folder)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.03}, daemon=True)
        self.thread.start()
        self.origin = self.server.site.origin

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, method, path, body=None, cookie=None, origin=None, workspace=None):
        headers = {"Content-Type": "application/json", "Origin": origin or self.origin}
        if cookie:
            headers["Cookie"] = cookie
        if workspace:
            headers["X-CarCare-Workspace"] = workspace
        with closing(HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)) as conn:
            conn.request(method, path, json.dumps(body).encode() if body is not None else None, headers=headers)
            resp = conn.getresponse()
            output = resp.read().decode("utf-8-sig")
            return resp.status, json.loads(output) if "application/json" in resp.getheader("Content-Type") else output, dict(resp.getheaders())

    def register(self, username):
        status, _, headers = self.request("POST", "/api/auth/register", {"username": username, "password": self.password})
        self.assertEqual(status, 201)
        self.assertIn("HttpOnly", headers["Set-Cookie"])
        self.assertIn("SameSite=Strict", headers["Set-Cookie"])
        return headers["Set-Cookie"].split(";")[0]

    def test_signed_out_routes_and_browser_entry(self):
        self.assertIn("Create a local account", self.request("GET", "/")[1])
        self.assertEqual(self.request("GET", "/health")[:2], (200, {"status":"ok"}))
        for method, path in [("GET", "/api/vehicles"), ("GET", "/api/dashboard?vehicle_id=1"),
                             ("GET", "/api/answer?vehicle_id=1&question=oil"), ("GET", "/api/export?vehicle_id=1"),
                             ("POST", "/api/records"), ("PUT", "/api/vehicles/1"), ("DELETE", "/api/records/1"),
                             ("POST", "/api/demo"), ("GET", "/api/receipt-assist"), ("POST", "/api/receipt-draft")]:
            with self.subTest(path=path):
                self.assertEqual(self.request(method, path)[0], 401)
        self.assertEqual(self.request("POST", "/internal/v1/prepare-information", {})[0], 404)
        self.assertEqual(self.request("POST", "/api/auth/register", {}, origin="https://other.example")[0], 403)

    def test_accounts_cannot_read_or_change_each_others_records(self):
        a, b = self.register("owner-one"), self.register("owner-two")
        self.assertEqual(self.request("POST", "/api/demo", {}, a)[0], 201)
        self.assertEqual(self.request("GET", "/api/vehicles", cookie=b)[:2], (200, []))
        for path in ("/api/dashboard?vehicle_id=1", "/api/answer?vehicle_id=1&question=oil", "/api/export?vehicle_id=1"):
            self.assertEqual(self.request("GET", path, cookie=b)[0], 404)
        self.assertEqual(self.request("PUT", "/api/vehicles/1", {"name":"Changed","mileage":99999}, b)[0], 404)
        self.assertEqual(self.request("DELETE", "/api/records/1", cookie=b)[0], 404)
        self.assertEqual(self.request("DELETE", "/api/reminders/1", cookie=b)[0], 404)
        original = self.request("GET", "/api/dashboard?vehicle_id=1", cookie=a)[1]
        self.assertEqual(original["total_cents"], 35999)
        self.assertEqual(len(original["records"]), 3)
        status, car, _ = self.request("POST", "/api/vehicles", {"name":"Second owner's car","mileage":123}, b)
        self.assertEqual(status, 201)
        self.assertEqual(car["id"], 1)
        self.assertEqual(self.request("GET", "/api/dashboard?vehicle_id=1", cookie=b)[1]["records"], [])
        self.assertNotIn("Demo garage", self.request("GET", "/api/export?vehicle_id=1", cookie=b)[1])
        self.assertNotIn("Second owner", str(self.request("GET", "/api/vehicles", cookie=a)[1]))
        self.assertEqual(self.request("POST", "/api/demo", {}, b, origin="https://other.example")[0], 403)

    def test_v08_two_owners_during_one_receipt_runtime_outage(self):
        """Exercise the public account workflow in one shared, controlled outage."""
        owners = ("v08-alder", "v08-birch")
        names = ("Alder sedan", "Birch wagon")
        cookies = [self.register(owner) for owner in owners]
        selected = []
        expected = [[], []]
        events = []

        def stamp():
            return datetime.now(timezone.utc).isoformat(timespec="milliseconds")

        def save(i, phase, item, cents, mileage):
            provider = f"{names[i]} {phase} workshop"
            record = dict(vehicle_id=selected[i], service_date="2025-10-01" if phase == "baseline" else "2025-11-01",
                          service_item=item, category="Maintenance", mileage=mileage, cost=f"{cents // 100}.{cents % 100:02d}",
                          provider=provider, notes="", owner_confirmed=True)
            status, result, _ = self.request("POST", "/api/records", record, cookies[i])
            self.assertEqual(status, 201)
            row = dict(id=result["id"], vehicle_id=selected[i], service_date=record["service_date"],
                       service_item=item, category="Maintenance", mileage=mileage, cost_cents=cents, provider=provider)
            expected[i].append(row)
            events.append(dict(utc=stamp(), action="confirmed_save", phase=phase, owner=owners[i], http=status, row=row))

        def snapshot(stage):
            ledgers = []
            summary = []
            for i, owner in enumerate(owners):
                cookie = cookies[i]
                self.assertEqual(self.request("GET", "/api/auth/session", cookie=cookie)[:2], (200, {"username": owner}))
                status, vehicles, _ = self.request("GET", "/api/vehicles", cookie=cookie)
                self.assertEqual(status, 200)
                self.assertEqual([(v["id"], v["name"]) for v in vehicles], [(selected[i], names[i])])
                status, dash, _ = self.request("GET", f"/api/dashboard?vehicle_id={selected[i]}", cookie=cookie)
                self.assertEqual(status, 200)
                self.assertEqual(dash["vehicle"]["name"], names[i])
                rows = sorted(dash["records"], key=lambda r: r["id"])
                self.assertEqual(len(rows), len(expected[i]))
                for row, target in zip(rows, expected[i]):
                    self.assertEqual({key: row[key] for key in target}, target)
                self.assertEqual(dash["total_cents"], sum(row["cost_cents"] for row in expected[i]))
                ledgers.append((vehicles, dash))
                summary.append(dict(owner=owner, vehicles=[v["name"] for v in vehicles],
                                    vehicle_id=selected[i], rows=[r["id"] for r in rows],
                                    providers=[r["provider"] for r in rows], total_cents=dash["total_cents"]))
            events.append(dict(utc=stamp(), action="read_both", stage=stage, ledgers=summary))
            return ledgers

        def fail_drafts():
            for i, owner in enumerate(owners):
                status, result, _ = self.request("POST", "/api/receipt-draft",
                    {"vehicle_id": selected[i], "receipt_text": f"Test receipt for {names[i]}."}, cookies[i])
                self.assertEqual((status, result["status"], result["reason"], result["proposal"]),
                                 (503, "unavailable", "runtime_unavailable", None))
                events.append(dict(utc=stamp(), action="draft", owner=owner, http=status,
                                   reason=result["reason"], proposal=result["proposal"]))

        for i, name in enumerate(names):
            status, vehicle, _ = self.request("POST", "/api/vehicles", {"name": name, "mileage": 15000}, cookies[i])
            self.assertEqual(status, 201)
            selected.append(vehicle["id"])
            save(i, "baseline", "Inspection", (2000, 3500)[i], 12000)
        self.assertEqual(selected, [1, 1])
        before = snapshot("before_outage")

        # Reserve an unused loopback TCP port without listening. The real adapter
        # receives a connection refusal throughout this window, on both accounts.
        with socket.socket() as offline:
            offline.bind(("127.0.0.1", 0))
            with patch.object(receipt_runtime, "RUNTIME_PORT", offline.getsockname()[1]), patch.dict(
                    os.environ, {"CARCARE_OLLAMA_MODEL": receipt_runtime.PINNED_MODEL}):
                started = stamp()
                fail_drafts()
                self.assertEqual(snapshot("failed_drafts"), before)
                save(0, "outage", "Oil change", 6000, 15100)
                after_a = snapshot("after_alder_save")
                self.assertEqual(after_a[1], before[1])
                save(1, "outage", "Tire rotation", 9000, 15200)
                after_b = snapshot("after_birch_save")
                self.assertEqual(after_b[0], after_a[0])
                fail_drafts()
                self.assertEqual(snapshot("end_of_outage"), after_b)
                ended = stamp()

        # New application instance and fresh sign-ins, reading the same ledger files.
        self.stop()
        self.start_site()
        for i, owner in enumerate(owners):
            status, _, headers = self.request("POST", "/api/auth/login", {"username": owner, "password": self.password})
            self.assertEqual(status, 200)
            cookies[i] = headers["Set-Cookie"].split(";")[0]
        self.assertEqual(snapshot("after_restart_and_new_sign_ins"), after_b)

        destination = os.environ.get("CARCARE_V08_EVIDENCE")
        if destination:
            backend = Path(owner_site.__file__).parent
            sources = ["owner_site.py", "app.py", "receipt_runtime.py", "function_f22.py"]
            artifact = dict(case="V08", requirement=289490, test_case=319974, result="PASS",
                            utc_outage_start=started, utc_outage_end=ended,
                            fault="Configured receipt runtime on one reserved non-listening loopback TCP endpoint",
                            scope="Two synthetic authenticated local owners, one shared injected outage",
                            os=platform.system(), python=platform.python_version(),
                            backend_sha256={f: hashlib.sha256((backend / f).read_bytes()).hexdigest() for f in sources},
                            events=events)
            Path(destination).write_text(json.dumps(artifact, indent=2) + "\n", encoding="utf-8")

    def test_owner_scoped_manual_and_question_with_colliding_vehicle_ids(self):
        owner_a, owner_b = self.register("manual-a"), self.register("manual-b")
        for cookie in (owner_a, owner_b):
            self.assertEqual(self.request("POST", "/api/demo", {}, cookie)[0], 201)
        _, result, _ = self.request("POST", "/api/manual/import", {
            "vehicle_id": 1, "title": "Owner A test guide", "text": "Rotate tires every 9,000 km."}, owner_a)
        manual_id = result["manual"]["id"]
        page = f"/api/manual/page?manual_id={manual_id}&vehicle_id=1&page=1"
        self.assertEqual(self.request("GET", page, cookie=owner_b)[0], 404)
        self.assertEqual(self.request("GET", page)[0], 401)
        self.assertIsNone(self.request("GET", "/api/manual?vehicle_id=1", cookie=owner_b)[1]["manual"])
        question = {"vehicle_id": 1, "source": "manual", "question": "How often should I rotate tires?"}
        self.assertTrue(self.request("POST", "/api/questions", question, owner_a)[1]["manual_sources"])
        self.assertEqual(self.request("POST", "/api/questions", question, owner_b)[1]["manual_sources"], [])
        confirm = {"vehicle_id": 1, "manual_id": manual_id, "candidate_index": 0, "owner_confirmed": True}
        self.assertNotEqual(self.request("POST", "/api/manual/confirm", confirm, owner_b)[0], 200)
        self.assertEqual(self.request("POST", "/api/manual/confirm", confirm, owner_a)[0], 200)
        rules = self.request("GET", "/api/dashboard?vehicle_id=1", cookie=owner_a)[1]["reminders"]
        self.assertEqual(next(r["interval_km"] for r in rules if r["service_item"] == "Tire rotation"), 9000)

    def test_calendar_download_is_scoped_to_signed_in_ledger(self):
        a, b = self.register("calendar-a"), self.register("calendar-b")
        self.request("POST", "/api/demo", {}, cookie=a)
        dashboard = self.request("GET", "/api/dashboard?vehicle_id=1", cookie=a)[1]
        rule = next(r for r in dashboard["reminders"] if r["service_item"] == "Tire rotation")
        path = f'/api/reminders/{rule["id"]}/calendar.ics'
        status, event, headers = self.request("GET", path, cookie=a)
        self.assertEqual(status, 200)
        self.assertIn("text/calendar", headers["Content-Type"])
        self.assertIn(".ics", headers["Content-Disposition"])
        self.assertIn("BEGIN:VALARM", event)
        self.assertEqual(self.request("GET", path, cookie=b)[0], 404)
        self.assertEqual(self.request("GET", path)[0], 401)
        self.assertEqual(self.request("GET", "/api/reminders/bad/calendar.ics", cookie=a)[0], 404)
        self.assertEqual(self.request("GET", "/api/reminders/999999999999999999999/calendar.ics", cookie=a)[0], 404)

    def test_login_logout_rotation_and_expiration(self):
        a = self.register("Returning.Owner")
        self.assertIn('id="sign-out"', self.request("GET", "/", cookie=a)[1])
        self.assertEqual(self.request("GET", "/api/auth/session", cookie=a)[1], {"username":"returning.owner"})
        status, _, _ = self.request("POST", "/api/auth/login", {"username":"returning.owner","password":"incorrect"})
        self.assertEqual(status, 401)
        status, _, response_headers = self.request("POST", "/api/auth/login",
                         {"username":"returning.owner","password":self.password}, a)
        self.assertEqual(status, 200)
        rotated = response_headers["Set-Cookie"].split(";")[0]
        self.assertNotEqual(rotated, a)
        self.assertEqual(self.request("GET", "/api/vehicles", cookie=a)[0], 401)
        self.assertEqual(self.request("POST", "/api/auth/logout", cookie=rotated)[0], 200)
        self.assertEqual(self.request("GET", "/api/vehicles", cookie=rotated)[0], 401)
        _, _, headers = self.request("POST", "/api/auth/login", {"username":"returning.owner","password":self.password})
        with closing(self.server.site.db()) as db, db:
            db.execute("UPDATE sessions SET expires=?", (int(time.time()) - 1,))
            stored = db.execute("SELECT salt,password FROM owners").fetchone()
            self.assertEqual((len(stored[0]),len(stored[1])), (16,32))
        self.assertEqual(self.request("GET", "/api/vehicles", cookie=headers["Set-Cookie"].split(";")[0])[0], 401)

    def test_stale_tab_cannot_write_after_switching_accounts(self):
        a, b = self.register("old-tab"), self.register("new-tab")
        html = self.request("GET", "/", cookie=a)[1]
        old_id = re.search(r'name="carcare-workspace" content="([a-f0-9]{32})"', html).group(1)
        self.assertEqual(self.request("POST", "/api/demo", {}, cookie=b, workspace=old_id)[0], 409)
        self.assertEqual(self.request("GET", "/api/vehicles", cookie=b)[1], [])

    def test_signup_validation_and_separate_new_ledger(self):
        legacy = self.folder / "old-single-owner.sqlite3"
        with closing(sqlite3.connect(legacy)) as db, db:
            db.execute("CREATE TABLE secret(x)")
            db.execute("INSERT INTO secret VALUES('previous private records')")
        original = legacy.read_bytes()
        self.assertEqual(self.request("POST", "/api/auth/register", {"username":"one","password":"short"})[0], 400)
        self.assertEqual(self.request("POST", "/api/auth/register", {"username":"../other","password":self.password})[0], 400)
        owner = self.register("new-user")
        self.assertEqual(self.request("GET", "/api/vehicles", cookie=owner)[1], [])
        self.assertEqual(self.request("POST", "/api/auth/register", {"username":"NEW-USER","password":self.password})[0], 409)
        self.assertEqual(original, legacy.read_bytes())

    def test_account_attempt_budget(self):
        for _ in range(10):
            self.assertTrue(self.server.site.allow_attempt("same device", "demo"))
        self.assertFalse(self.server.site.allow_attempt("same device", "demo"))


"""One-off V08 TCP fixture diagnostic. Uses only the local loopback interface."""

import json
import platform
import socket
import sys
import time
import unittest


class V08SocketProbe(unittest.TestCase):
    def test_bound_and_released_loopback_port(self):
        timeout = 1.0

        def probe(phase, address):
            start = time.monotonic()
            outcome = {"phase": phase, "error": None, "errno": None}
            try:
                with socket.create_connection(address, timeout=timeout):
                    outcome["response"] = "connected"
            except OSError as exc:
                outcome.update(response="exception", error=type(exc).__name__,
                               errno=exc.errno, detail=str(exc))
            outcome["elapsed_s"] = round(time.monotonic() - start, 3)
            return outcome

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as reserved:
            reserved.bind(("127.0.0.1", 0))
            address = reserved.getsockname()
            bound = probe("bound_no_listener", address)

        released = probe("same_port_after_close", address)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            listening = probe("listening_control", listener.getsockname())

        report = {"platform": platform.platform(), "python": sys.version.split()[0],
                  "timeout_s": timeout, "observations": [bound, released, listening]}
        print("V08_SOCKET_PROBE " + json.dumps(report, sort_keys=True), flush=True)
        self.assertEqual(listening["response"], "connected")
