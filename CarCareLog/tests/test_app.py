import importlib.util
import json
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from backend import app


class QuietHandler(app.Handler):
    def log_message(self, *args):
        pass


class AppTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        app.DB_PATH = Path(self.temp.name) / "test.db"
        app.init_db()
        self.server = app.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()

    def call(self, path, method="GET", body=None, headers=None):
        headers = headers or {}
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = Request(self.base + path, json.dumps(body).encode() if body is not None else None, headers, method=method)
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as exc:
            response = exc
        with response:
            payload = response.read()
            return response.status, json.loads(payload) if "application/json" in response.headers["Content-Type"] else payload

    def car(self, name="Test car", mileage=12000):
        status, car = self.call("/api/vehicles", "POST", {"name": name, "mileage": mileage})
        self.assertEqual(status, 201)
        return car["id"]

    def record(self, car, *, path="/api/records", **changes):
        body = dict(vehicle_id=car, service_date=date.today().isoformat(), service_item="Oil change",
                    category="Maintenance", mileage=10000, cost="80.25", provider="Garage", notes="", owner_confirmed=True)
        body.update(changes)
        return self.call(path, "POST", body)

    def dashboard(self, car):
        status, data = self.call(f"/api/dashboard?vehicle_id={car}")
        self.assertEqual(status, 200)
        return data

    def rule(self, car, km=5000, months=6, service="Oil change"):
        return self.call("/api/reminders", "POST", dict(vehicle_id=car, service_item=service,
                         interval_km=km, interval_months=months, reference="Test owner's manual, p. 12"))

    def test_mileage_calendar_uses_confirmed_rate_and_preserves_odometer(self):
        day = date.today()
        car = self.car(mileage=11000)
        self.record(car, service_date=(day-timedelta(days=20)).isoformat(), mileage=10000)
        self.record(car, service_date=(day-timedelta(days=10)).isoformat(), mileage=10500, service_item="Battery")
        self.rule(car, km=1250, months=0)
        data = self.dashboard(car)
        rule = data["reminders"][0]
        self.assertEqual((data["vehicle"]["mileage"], rule["due_mileage"], rule["average_km_per_day"]),
                         (11000, 11250, 50.0))
        self.assertIsNone(rule["due_date"])
        expected = day + timedelta(days=5)
        self.assertEqual(rule["estimated_date"], expected.isoformat())
        code, event = self.call(f"/api/reminders/{rule['id']}/calendar.ics")
        self.assertEqual(code, 200)
        self.assertIn(f"DTSTART:{expected:%Y%m%d}T090000".encode(), event)
        self.assertIn(b"Estimated mileage reminder", event)
        self.assertIn(b"TRIGGER:-P1D", event)
        self.assertEqual(self.dashboard(car)["vehicle"]["mileage"], 11000)
        self.call(f"/api/vehicles/{car}", "PUT", dict(name="Test car", mileage=11250))
        self.assertEqual(self.call(f"/api/reminders/{rule['id']}/calendar.ics")[0], 400)

    def test_unusable_driving_history_suppresses_estimate(self):
        from backend.function_f22 import driving_history, mileage_calendar_date
        day = date(2026, 12, 2)
        vehicle = {"mileage": 11000}
        def record(offset, km):
            return dict(service_date=(day-timedelta(days=offset)).isoformat(), mileage=km)
        for samples in ([], [record(2,20)], [record(2,20),record(2,30)],
                        [record(2,20),record(1,20)], [record(2,30),record(1,20)]):
            self.assertIsNone(driving_history(samples, vehicle, day))
        history = driving_history([record(10,100),record(5,200)], vehicle, day)
        self.assertIsNone(mileage_calendar_date(history, 250, day))
        self.assertIsNone(mileage_calendar_date(history, 10**12, day))
        self.assertEqual(mileage_calendar_date(history, 401, day), (day+timedelta(days=6)).isoformat())

    def test_profile_legacy_update_validation_and_vehicle_isolation(self):
        car = self.car()
        other = self.car("Other")
        endpoint = f"/api/vehicles/{car}"
        base = dict(name="Test car", mileage=12000)
        status, result = self.call(endpoint, "PUT", dict(**base, model_year=2019, model="540i",
                                                        oil_spec="Test manual grade"))
        self.assertEqual(status, 200)
        self.assertEqual(result["model_year"], 2019)
        self.call(endpoint, "PUT", base)
        self.assertEqual(self.dashboard(car)["vehicle"]["oil_spec"], "Test manual grade")
        self.assertFalse(self.dashboard(other)["vehicle"]["oil_spec"])
        self.assertEqual(self.call(endpoint, "PUT", dict(**base, model_year="invalid"))[0], 400)
        self.assertEqual(self.dashboard(car)["vehicle"]["model"], "540i")

    def test_normal_and_severe_presets_persist_independently(self):
        car = self.car()
        other = self.car("Other")
        endpoint = "/api/reminders"
        def save(duty, km, months):
            return self.call(endpoint, "POST", dict(vehicle_id=car, service_item="Oil change", duty=duty,
                             interval_km=km, interval_months=months, reference="Example manual "+duty))[0]
        self.assertEqual(save("Normal",10000,12), 200)
        self.assertEqual(save("Severe",5000,6), 200)
        app.init_db()
        rule = self.dashboard(car)["reminders"][0]
        self.assertEqual((rule["interval_km"],rule["presets"]["Normal"]["interval_km"]), (5000,10000))
        self.assertEqual(save("Normal",10000,12), 200)
        restored = self.dashboard(car)["reminders"][0]
        self.assertEqual((restored["interval_km"],restored["presets"]["Severe"]["interval_months"]), (10000,6))
        self.assertEqual(save("invalid",3000,3),400)
        self.assertEqual(self.dashboard(other)["reminders"],[])

    def test_record_lifecycle_and_exact_costs(self):
        car = self.car()
        _, row = self.record(car, cost="0.10")
        self.record(car, cost="0.20", category="Repair")
        data = self.dashboard(car)
        self.assertEqual(data["total_cents"], 30)
        self.assertEqual(data["monthly"][0]["Maintenance"], 10)
        self.assertEqual(data["monthly"][0]["Repair"], 20)
        original = data["records"][-1]
        body = {**original, "cost": "12.34", "notes": "Updated", "owner_confirmed": True}
        self.assertEqual(self.call(f'/api/records/{row["id"]}', "PUT", body)[0], 200)
        self.assertEqual(self.dashboard(car)["total_cents"], 1254)
        self.assertEqual(self.call(f'/api/records/{row["id"]}', "DELETE")[0], 200)
        self.assertEqual(self.dashboard(car)["total_cents"], 20)
        app.init_db()
        self.assertEqual(len(self.dashboard(car)["records"]), 1)

    def test_concurrent_replay_of_confirmed_save_has_one_record(self):
        car = self.car()
        key = "repeat-save-test-key-0001"
        with ThreadPoolExecutor(max_workers=2) as pool:
            a, b = pool.map(lambda _: self.record(car, operation_id=key, cost="89.99"), range(2))
        self.assertEqual(a, b)
        self.assertEqual(a[0], 201)
        self.assertEqual(self.dashboard(car)["total_cents"], 8999)
        self.assertEqual(self.record(car, operation_id=key, cost="90.00")[0], 409)
        self.assertEqual(self.record(car, operation_id=key, owner_confirmed=False)[0], 400)
        self.assertEqual(self.record(self.car("Other car"), operation_id=key)[0], 201)
        self.assertEqual(len(self.dashboard(car)["records"]), 1)

    def test_replaying_deleted_operation_does_not_recreate_it(self):
        car = self.car()
        key = "deleted-save-test-key-0001"
        _, created = self.record(car, operation_id=key)
        self.assertEqual(self.call(f'/api/records/{created["id"]}', "DELETE")[0], 200)
        self.record(car, cost="1.00")
        self.assertEqual(self.record(car, operation_id=key)[0], 410)
        self.assertEqual(self.dashboard(car)["total_cents"], 100)

    def test_bundled_dashboard_matches_separate_read(self):
        car = self.car()
        self.rule(car)
        fields = dict(vehicle_id=car, service_date=date.today().isoformat(),
                      service_item="Oil change", category="Maintenance", mileage=10000,
                      cost="89.99", owner_confirmed=True)
        status, saved = self.call("/api/records?include=dashboard", "POST", fields)
        self.assertEqual(status, 201)
        self.assertEqual(saved["dashboard"], self.dashboard(car))
        self.assertEqual(saved["dashboard"]["reminders"][0]["record_id"], saved["id"])

    def test_bundled_read_failure_preserves_confirmed_record(self):
        car = self.car()
        with patch.object(app.Handler, "measured_dashboard",
                          side_effect=sqlite3.OperationalError("test read failure")):
            status, saved = self.record(car, path="/api/records?include=dashboard",
                                        operation_id="bundled-read-failure-001")

        self.assertEqual(status, 201)
        self.assertEqual(saved, {"id": saved["id"], "dashboard_unavailable": True})
        records = self.dashboard(car)["records"]
        self.assertEqual([record["id"] for record in records], [saved["id"]])

    def test_invalid_data_is_not_saved(self):
        car = self.car()
        for changes in [dict(cost="NaN"), dict(cost="-1"), dict(cost="1.001"),
                        dict(mileage="1.5"), dict(service_date="2026-02-30"),
                        dict(service_date=(date.today()+timedelta(days=1)).isoformat()), dict(service_item="Unknown")]:
            self.assertEqual(self.record(car, **changes)[0], 400, changes)
        self.assertEqual(self.dashboard(car)["records"], [])

    def test_mileage_update_and_reminder_recalculation(self):
        car = self.car(mileage=14200)
        self.record(car, mileage=10000)
        self.rule(car)
        self.assertEqual(self.dashboard(car)["reminders"][0]["status"], "Upcoming")
        self.call(f"/api/vehicles/{car}", "PUT", dict(name="Test car", mileage=15000))
        self.assertEqual(self.dashboard(car)["reminders"][0]["status"], "Due / overdue")
        self.record(car, mileage=16000)
        data = self.dashboard(car)
        self.assertEqual(data["vehicle"]["mileage"], 16000)
        self.assertEqual(data["reminders"][0]["status"], "Scheduled")
        self.assertEqual(data["reminders"][0]["due_mileage"], 21000)
        self.assertEqual(self.call(f"/api/vehicles/{car}", "PUT", dict(name="Test car", mileage=100))[0], 400)

    def test_date_interval_and_deletion_recalculate(self):
        car = self.car()
        self.record(car, service_date=(date.today()-timedelta(days=200)).isoformat())
        self.rule(car, km=0, months=6)
        self.assertEqual(self.dashboard(car)["reminders"][0]["status"], "Due / overdue")
        _, newest = self.record(car)
        self.assertEqual(self.dashboard(car)["reminders"][0]["status"], "Scheduled")
        self.call(f'/api/records/{newest["id"]}', "DELETE")
        self.assertEqual(self.dashboard(car)["reminders"][0]["status"], "Due / overdue")

    def test_missing_history_and_month_end(self):
        car = self.car()
        self.rule(car)
        self.assertEqual(self.dashboard(car)["reminders"][0]["status"], "Needs service history")
        self.assertEqual(app.add_months(date(2024, 1, 31), 1), date(2024, 2, 29))
        self.assertEqual(app.add_months(date(2025, 1, 31), 1), date(2025, 2, 28))
        self.assertEqual(self.rule(car, km=0, months=0)[0], 400)

    def test_vehicle_selection_limits_dashboard_and_export(self):
        first, second = self.car(), self.car("Second car")
        self.record(first, provider="FirstGarage")
        self.record(second, provider="SecondGarage")
        self.assertEqual(len(self.dashboard(first)["records"]), 1)
        _, csv = self.call(f"/api/export?vehicle_id={first}")
        self.assertIn(b"FirstGarage", csv)
        self.assertNotIn(b"SecondGarage", csv)

    def test_csv_unicode_and_formula_escaping(self):
        car = self.car()
        self.record(car, provider="=1+1", notes="Ölwechsel-Notiz, line\nnext")
        status, csv = self.call(f"/api/export?vehicle_id={car}")
        self.assertEqual(status, 200)
        self.assertIn("'=1+1", csv.decode("utf-8-sig"))
        self.assertIn("Ölwechsel-Notiz", csv.decode("utf-8-sig"))

    def test_grounded_answers_and_insufficient_evidence(self):
        car = self.car()
        _, answer = self.call(f"/api/answer?vehicle_id={car}&question=oil")
        self.assertIn("Insufficient evidence", answer["answer"])
        self.assertEqual(answer["record_ids"], [])
        _, record = self.record(car)
        _, answer = self.call(f"/api/answer?vehicle_id={car}&question=oil")
        self.assertEqual(answer["record_ids"], [record["id"]])

    def test_local_origin_and_no_database_download(self):
        self.assertEqual(self.call("/api/vehicles", "POST", dict(name="Blocked", mileage=0), {"Origin": "https://example.com"})[0], 403)
        self.assertEqual(self.call("/api/vehicles", headers={"Host": "example.com"})[0], 403)
        self.assertEqual(self.call("/data/carcare.db")[0], 404)
        self.assertEqual(self.call("/api/vehicles")[1], [])

    def test_demo_is_opt_in_and_does_not_duplicate(self):
        self.assertEqual(self.call("/api/vehicles")[1], [])
        status, result = self.call("/api/demo", "POST", {})
        self.assertEqual(status, 201)
        self.assertEqual(len(self.dashboard(result["vehicle_id"])["records"]), 3)
        self.assertEqual(self.call("/api/demo", "POST", {})[0], 400)


if __name__ == "__main__":
    unittest.main()
