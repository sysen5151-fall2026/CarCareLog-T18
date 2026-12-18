"""C1 local operator inputs. Use disposable SQLite data and the real CLI parser."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from backend import app, receipt_runtime, recovery
from tools import recover_storage


class OperatorInstructions(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root / "private.sqlite3"

    def invoke(self, *argv):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                recover_storage.main(list(argv))
            except SystemExit as exc:
                return exc.code, out.getvalue(), err.getvalue()
        return 0, out.getvalue(), err.getvalue()

    def test_ASR_1_1_5_backup_list_and_restore_missing_ledger(self):
        app.init_db(self.db)
        target = ("--ledger", str(self.db))
        code, output, error = self.invoke("backup", *target)
        self.assertEqual(code, 0, error)
        snapshot = recovery.RecoveryManager.for_ledger(self.db).generations()[0]
        self.assertIn(snapshot.name, output)
        self.assertEqual(self.invoke("list", *target), (0, str(snapshot) + "\n", ""))
        self.db.unlink()
        code, output, error = self.invoke("recover", *target)
        self.assertEqual(code, 0, error)
        self.assertIn("Database integrity checked", output)
        recovery.check_db(self.db)

    def test_invalid_instructions_do_not_create_storage(self):
        for argv in (("erase", "--ledger", str(self.db)),
                     ("list", "--led", str(self.db)),
                     ("backup", "--accounts", "  "),
                     ("list", "--ledger", str(self.db), "--accounts", str(self.root))):
            with self.subTest(argv=argv):
                self.assertEqual(self.invoke(*argv)[0], 2)
                self.assertEqual(list(self.root.iterdir()), [])

    def test_missing_required_input(self):
        for argv in ((), ("backup",), ("recover", "--ledger"), ("list", "--accounts")):
            with self.subTest(argv=argv):
                self.assertEqual(self.invoke(*argv)[0], 2)
                self.assertEqual(list(self.root.iterdir()), [])

    def test_unknown_storage_location_never_creates_an_archive(self):
        for action in ("list", "backup", "recover"):
            for flag in ("--ledger", "--accounts"):
                with self.subTest(action=action, flag=flag):
                    code, out, err = self.invoke(action, flag, str(self.root / "typo" / "unknown"))
                    self.assertEqual((code, out), (1, ""))
                    self.assertIn("storage path", err)
                    self.assertEqual(list(self.root.iterdir()), [])

    def test_denied_lock_aborts_before_maintenance_and_hides_path(self):
        app.init_db(self.db)
        before = self.db.read_bytes()
        with patch.object(recover_storage, "service_lock", side_effect=PermissionError(str(self.db))), \
                patch.object(recovery.RecoveryManager, "snapshot") as snapshot, \
                patch.object(recovery.RecoveryManager, "recover") as recover:
            for action in ("backup", "recover", "list"):
                code, out, err = self.invoke(action, "--ledger", str(self.db))
                self.assertEqual((code, out), (1, ""))
                self.assertIn("access denied", err)
                self.assertNotIn(self.db.name, err)
            snapshot.assert_not_called()
            recover.assert_not_called()
        self.assertEqual(self.db.read_bytes(), before)

    def test_runtime_port_and_timeout_bounds(self):
        for port, timeout, expected in [
            ("1", "0.5", (1, 0.5)),
            ("65535", "7.5", (65535, 7.5)),
            ("65536", "inf", (11434, 60.0)),
            ("0", "nan", (11434, 60.0)),
            ("bad", "1e200", (11434, 60.0)),
        ]:
            with self.subTest(port=port, timeout=timeout), patch.dict(
                os.environ, {"CARCARE_OLLAMA_PORT": port, "CARCARE_OLLAMA_TIMEOUT": timeout}
            ):
                self.assertEqual(receipt_runtime.runtime_settings(), expected)
