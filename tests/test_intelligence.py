"""Phase 8 integration tests; run: python -m unittest discover -s tests -v"""
from contextlib import closing
import csv
import os
import queue
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

import customtkinter as ctk

from core.analytics import TrafficHistory
from core.database import EventStore
from core.diagnostics import run_diagnostics
from core.intelligence import IntelligenceEngine, format_intelligence_report
from core.reports import archive_report
from core.security import ConnectionChangeTracker
from core.settings import load_settings, save_settings
from ui.app import SentinelApp
from ui.intelligence import IntelligenceTab
from ui.report_archive import ReportArchiveTab
from ui.security import SecurityTab


class SentinelIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "sentinel.db"
        with closing(sqlite3.connect(str(self.db_path))) as con:
            with con:
                con.execute("""CREATE TABLE events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    category TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    message TEXT NOT NULL
                )""")
                con.execute(
                    "INSERT INTO events(timestamp, category, severity, message) VALUES (?, ?, ?, ?)",
                    (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "LEGACY", "INFO", "Phase 6 event retained")
                )
        self.store = EventStore(self.db_path)

    def tearDown(self):
        self.store = None
        self.temp_dir.cleanup()

    def test_01_phase6_database_migration_retains_events(self):
        events = self.store.get_events(limit=10)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0][1], "LEGACY")
        self.assertEqual(events[0][3], "Phase 6 event retained")

    def test_02_persistent_performance_and_traffic_samples(self):
        now = datetime.now()
        self.store.add_performance_sample(now - timedelta(seconds=10), 20.0, 45.0, 60.0)
        self.store.add_performance_sample(now, 30.0, 50.0, 61.0)
        self.store.add_traffic_sample(now - timedelta(seconds=10), 1024.0, 512.0, 10000, 20000)
        self.store.add_traffic_sample(now, 2048.0, 1024.0, 12000, 22000)

        counts = self.store.sample_counts()
        self.assertEqual(counts["performance"], 2)
        self.assertEqual(counts["traffic"], 2)

    def test_03_event_search_and_csv_export(self):
        self.store.add_event("DNS", "Resolved example.com to 93.184.216.34", "INFO")
        self.store.add_event("RESOURCE", "CPU usage reached 92.0%", "NOTICE")

        filtered = self.store.get_events(limit=50, search="DNS")
        self.assertEqual(len(filtered), 1)
        self.assertIn("example.com", filtered[0][3])

        csv_path = Path(self.temp_dir.name) / "events_export.csv"
        exported_count = self.store.export_csv(csv_path)
        self.assertEqual(exported_count, 3)
        with open(csv_path, "r", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(rows[0], ["Timestamp", "Category", "Severity", "Message"])
        self.assertEqual(len(rows), 4)

    def test_04_snapshot_averages_peaks_and_prior_window_comparison(self):
        now = datetime.now()
        self.store.add_performance_sample(now - timedelta(hours=26), 10.0, 40.0, 50.0)
        self.store.add_traffic_sample(now - timedelta(hours=26), 1000.0, 500.0, 5000, 2500)
        self.store.add_performance_sample(now - timedelta(minutes=5), 20.0, 60.0, 55.0)
        self.store.add_traffic_sample(now - timedelta(minutes=5), 1500.0, 750.0, 9000, 4000)

        snapshot = IntelligenceEngine(self.store).build_snapshot(hours=24)
        self.assertAlmostEqual(snapshot["resource_stats"]["cpu"]["average"], 20.0)
        self.assertAlmostEqual(snapshot["resource_comparisons"]["cpu"], 100.0)
        self.assertAlmostEqual(snapshot["resource_comparisons"]["download"], 50.0)

    def test_05_temporal_event_correlation_window(self):
        now = datetime.now()
        self.store.add_performance_sample(now - timedelta(seconds=30), 75.0, 80.0, 65.0)
        self.store.add_traffic_sample(now - timedelta(seconds=20), 4096.0, 2048.0, 50000, 25000)
        self.store.add_event("RESOURCE", "High CPU burst observed", "NOTICE")

        correlations = IntelligenceEngine(self.store).correlate_events(hours=24)
        recent = [c for c in correlations if c["category"] == "RESOURCE"]
        self.assertEqual(len(recent), 1)
        self.assertIn("75.0%", recent[0]["context"])
        self.assertIn("4.0 KB/s", recent[0]["context"])

    def test_06_intelligence_report_formatting_and_branding(self):
        now = datetime.now()
        self.store.add_performance_sample(now, 25.0, 48.0, 60.0)
        snapshot = IntelligenceEngine(self.store).build_snapshot(hours=24)
        report = format_intelligence_report(snapshot, "CLASS12-LAB-PC")

        self.assertIn("FINAL RELEASE INTELLIGENCE REPORT", report)
        self.assertIn("CLASS12-LAB-PC", report)
        self.assertIn("EVENT CORRELATION", report)
        self.assertIn("INTERPRETATION AND LIMITATIONS", report)

    def test_07_traffic_history_ring_buffer(self):
        history = TrafficHistory(max_points=3)
        for rate in (100.0, 200.0, 300.0, 400.0):
            history.add(rate, rate / 2.0)
        down, up = history.values()
        self.assertEqual(down, [200.0, 300.0, 400.0])
        self.assertEqual(up, [100.0, 150.0, 200.0])
        avg_down, avg_up = history.averages()
        self.assertAlmostEqual(avg_down, 300.0)
        self.assertAlmostEqual(avg_up, 150.0)

    def test_08_settings_roundtrip_and_clamping(self):
        settings_file = Path(self.temp_dir.name) / "sentinel_settings.json"
        with mock.patch("core.settings.SETTINGS_PATH", settings_file):
            defaults = load_settings()
            self.assertEqual(defaults["alert_threshold"], 90)
            updated = save_settings({"alert_threshold": 80})
            self.assertEqual(updated["alert_threshold"], 80)
            reloaded = load_settings()
            self.assertEqual(reloaded["alert_threshold"], 80)

    def test_09_report_archive_creates_local_copy(self):
        source_report = Path(self.temp_dir.name) / "SENTINEL_Intelligence_Report.txt"
        source_report.write_text("Sample intelligence report content", encoding="utf-8")
        archive_dir = Path(self.temp_dir.name) / "reports"
        with mock.patch("core.reports.ARCHIVE_DIR", archive_dir):
            archived_path = Path(archive_report(source_report))
            self.assertTrue(archived_path.exists())
            self.assertEqual(archived_path.read_text(encoding="utf-8"), "Sample intelligence report content")

    def test_10_diagnostics_closes_sqlite_connection(self):
        opened = []
        real_connect = sqlite3.connect

        def tracked_connect(*args, **kwargs):
            conn = real_connect(*args, **kwargs)
            opened.append(conn)
            return conn

        with mock.patch("core.diagnostics.DB_PATH", self.db_path), \
                mock.patch("core.diagnostics.sqlite3.connect", side_effect=tracked_connect):
            checks = run_diagnostics()

        db_checks = [c for c in checks if c[0] == "SQLite database"]
        self.assertEqual(len(db_checks), 1)
        self.assertEqual(db_checks[0][2], "PASS")
        self.assertEqual(len(opened), 1)
        with self.assertRaises(sqlite3.ProgrammingError):
            opened[0].execute("SELECT 1")

    def _make_app_harness(self):
        app = SentinelApp.__new__(SentinelApp)
        app.worker_queue = queue.Queue()
        app.closing = False
        app._after_jobs = {}
        app.connections_loading = False
        app._connections_refresh_manual = False
        app.store = self.store
        app.change_tracker = ConnectionChangeTracker()
        app.last_connection_notices = set()
        app.footer_status = mock.Mock()
        app.connections_tab = mock.Mock()
        app.connections_tab.status = mock.Mock()
        app.security_tab = mock.Mock()
        app.events_tab = mock.Mock()
        app.command_tab = mock.Mock()
        app.after = mock.Mock(return_value="job_0")
        app.after_cancel = mock.Mock()
        return app

    def test_11_connection_worker_recovery_allows_subsequent_refresh(self):
        app = self._make_app_harness()
        app.connections_loading = True
        with mock.patch("ui.app.get_connections", side_effect=RuntimeError("socket failure")):
            app._connections_worker()
        app._poll_workers()

        self.assertFalse(app.connections_loading)
        app.connections_tab.status.configure.assert_called()

        sample_records = [{
            "protocol": "TCP", "local": "127.0.0.1:5000", "remote": "93.184.216.34:443",
            "status": "ESTABLISHED", "pid": "100", "process": "python.exe"
        }]
        with mock.patch("ui.app.threading.Thread") as thread_cls:
            app._refresh_connections()
            self.assertTrue(app.connections_loading)
            thread_cls.assert_called_once()

        with mock.patch("ui.app.get_connections", return_value=(sample_records, None)):
            app._connections_worker()
        app._poll_workers()

        self.assertFalse(app.connections_loading)
        app.connections_tab.set_records.assert_called_once_with(sample_records, None)

    def test_12_connection_change_tracker_skips_first_sample_and_avoids_duplicates(self):
        app = self._make_app_harness()
        conn_a = {
            "protocol": "TCP", "local": "127.0.0.1:5000", "remote": "93.184.216.34:443",
            "status": "ESTABLISHED", "pid": "100"
        }
        conn_b = {
            "protocol": "TCP", "local": "127.0.0.1:5001", "remote": "1.1.1.1:443",
            "status": "ESTABLISHED", "pid": "101"
        }

        app._handle_connection_changes([conn_a])
        app.security_tab.add_notice.assert_not_called()

        app._handle_connection_changes([conn_a, conn_b])
        self.assertEqual(app.security_tab.add_notice.call_count, 1)
        self.assertEqual(app.security_tab.add_notice.call_args[0][1], "New connection")

        app._handle_connection_changes([conn_a, conn_b])
        self.assertEqual(app.security_tab.add_notice.call_count, 1)

        with mock.patch.object(
            app.change_tracker, "compare",
            return_value={
                "new": [("TCP", "127.0.0.1:5001", "1.1.1.1:443", "ESTABLISHED", "101")],
                "ended": [],
                "first_sample": False,
            },
        ):
            app._handle_connection_changes([conn_a, conn_b])
        self.assertEqual(app.security_tab.add_notice.call_count, 1)

        app._handle_connection_changes([conn_a])
        self.assertEqual(app.security_tab.add_notice.call_count, 2)
        self.assertEqual(app.security_tab.add_notice.call_args[0][1], "Connection ended")

    def test_13_text_cleanup_and_security_table_theme(self):
        app_source = (Path(__file__).resolve().parent.parent / "ui" / "app.py").read_text(encoding="utf-8")
        self.assertNotIn("â€", app_source)
        self.assertNotIn("\\\\n\\\\n", app_source)

        root = ctk.CTk()
        root.withdraw()
        try:
            tab = SecurityTab(root, on_refresh=lambda: None)
            tab.add_notice("12:00:00", "New connection", "TCP 127.0.0.1:5000 -> 1.1.1.1:443 (ESTABLISHED, PID 100)")
            self.assertEqual(len(tab.tree.get_children()), 1)
            from tkinter import ttk
            style = ttk.Style()
            self.assertEqual(style.theme_use(), "clam")
            self.assertEqual(style.lookup("SentinelSecurity.Treeview", "background"), "#111C2E")
            self.assertEqual(
                style.lookup("SentinelSecurity.Treeview", "foreground", state=("selected",)),
                "#FFFFFF",
            )
        finally:
            for job in root.tk.call("after", "info"):
                root.after_cancel(job)
            root.destroy()

    def test_14_report_archive_treeview_selection_and_open(self):
        archive_dir = Path(self.temp_dir.name) / "archive"
        archive_dir.mkdir(parents=True, exist_ok=True)
        older = archive_dir / "SENTINEL_Report_old.txt"
        newer = archive_dir / "SENTINEL_Report_new.txt"
        older.write_text("older report", encoding="utf-8")
        newer.write_text("newer report", encoding="utf-8")
        os.utime(older, (1000000, 1000000))
        os.utime(newer, (2000000, 2000000))

        root = ctk.CTk()
        root.withdraw()
        try:
            with mock.patch("core.reports.ARCHIVE_DIR", archive_dir), \
                    mock.patch("ui.report_archive.REPORT_DIR", archive_dir):
                tab = ReportArchiveTab(root)
                self.assertEqual(len(tab.paths), 2)
                self.assertEqual(tab.paths[0].name, "SENTINEL_Report_new.txt")
                self.assertEqual(tab.paths[1].name, "SENTINEL_Report_old.txt")
                self.assertIsNone(tab._selected_index())

                tab.tree.selection_set("1")
                self.assertEqual(tab._selected_index(), 1)

                if os.name == "nt":
                    with mock.patch("ui.report_archive.os.startfile") as startfile_mock:
                        tab.open_selected()
                        startfile_mock.assert_called_once_with(str(older))
                else:
                    with mock.patch("ui.report_archive.subprocess.Popen") as popen_mock:
                        tab.open_selected()
                        self.assertIn(str(older), popen_mock.call_args[0][0])
        finally:
            for job in root.tk.call("after", "info"):
                root.after_cancel(job)
            root.destroy()

    def test_15_auto_refresh_connections_avoids_event_flood(self):
        app = self._make_app_harness()
        conn_a = {
            "protocol": "TCP", "local": "127.0.0.1:5000", "remote": "93.184.216.34:443",
            "status": "ESTABLISHED", "pid": "100"
        }
        conn_b = {
            "protocol": "TCP", "local": "127.0.0.1:5001", "remote": "1.1.1.1:443",
            "status": "ESTABLISHED", "pid": "101"
        }

        with mock.patch("ui.app.threading.Thread"):
            app._auto_refresh_connections()
        with mock.patch("ui.app.get_connections", return_value=([conn_a], None)):
            app._connections_worker()
        app._poll_workers()

        with mock.patch("ui.app.threading.Thread"):
            app._auto_refresh_connections()
        with mock.patch("ui.app.get_connections", return_value=([conn_a], None)):
            app._connections_worker()
        app._poll_workers()

        conn_events = self.store.get_events(limit=50, search="Loaded")
        self.assertEqual(len(conn_events), 0)

        with mock.patch("ui.app.threading.Thread"):
            app._auto_refresh_connections()
        with mock.patch("ui.app.get_connections", return_value=([conn_a, conn_b], None)):
            app._connections_worker()
        app._poll_workers()

        change_events = self.store.get_events(limit=50, search="CONNECTION_CHANGE")
        self.assertEqual(len(change_events), 1)
        self.assertEqual(len(self.store.get_events(limit=50, search="Loaded")), 0)

        with mock.patch("ui.app.threading.Thread"):
            app._refresh_connections()
        with mock.patch("ui.app.get_connections", return_value=([conn_a, conn_b], None)):
            app._connections_worker()
        app._poll_workers()

        self.assertEqual(len(self.store.get_events(limit=50, search="Loaded")), 1)

        with mock.patch("ui.app.threading.Thread"):
            app._auto_refresh_connections()
        with mock.patch("ui.app.get_connections", side_effect=RuntimeError("boom")):
            app._connections_worker()
        app._poll_workers()

        warnings = self.store.get_events(limit=50, search="Connection refresh failed")
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0][2], "WARNING")

    def test_16_event_store_since_and_correlate_beyond_300_events(self):
        now = datetime.now()
        self.store.add_performance_sample(now - timedelta(seconds=30), 65.0, 70.0, 55.0)
        self.store.add_event("TARGET", "In-window event must be correlated", "NOTICE")

        older_stamp = (now - timedelta(hours=30)).strftime("%Y-%m-%d %H:%M:%S")
        with closing(self.store._connect()) as con:
            with con:
                con.executemany(
                    "INSERT INTO events(timestamp, category, severity, message) VALUES (?, ?, ?, ?)",
                    [(older_stamp, "OLD_BULK", "INFO", f"Out of window #{i}") for i in range(350)]
                )

        # Backward compatibility without `since` still works.
        self.assertEqual(len(self.store.get_events(limit=10)), 10)
        self.assertEqual(len(self.store.get_events(limit=10, search="TARGET")), 1)

        cutoff = now - timedelta(hours=24)
        in_window = self.store.get_events(limit=None, since=cutoff)
        self.assertTrue(any(row[1] == "TARGET" for row in in_window))
        self.assertFalse(any(row[1] == "OLD_BULK" for row in in_window))

        correlations = IntelligenceEngine(self.store).correlate_events(hours=24)
        targets = [c for c in correlations if c["category"] == "TARGET"]
        self.assertEqual(len(targets), 1)
        self.assertIn("65.0%", targets[0]["context"])

    def test_17_sample_retrieval_retains_newest_in_chronological_order(self):
        now = datetime.now()
        for idx in range(1, 6):
            stamp = now - timedelta(seconds=(6 - idx) * 10)
            self.store.add_performance_sample(stamp, float(idx * 10), 40.0 + idx, 50.0)
            self.store.add_traffic_sample(stamp, float(idx * 100), float(idx * 50), idx * 1000, idx * 500)

        perf = self.store.get_performance_samples(hours=24, limit=3)
        traffic = self.store.get_traffic_samples(hours=24, limit=3)

        self.assertEqual([row[1] for row in perf], [30.0, 40.0, 50.0])
        self.assertEqual([row[1] for row in traffic], [300.0, 400.0, 500.0])
        self.assertLessEqual(perf[0][0], perf[1][0])
        self.assertLessEqual(perf[1][0], perf[2][0])

    def test_18_bisect_correlation_boundary_and_unsorted_samples(self):
        now = datetime.now().replace(microsecond=0)
        self.store.add_event("BOUNDARY", "Boundary correlation check", "NOTICE")
        event_stamp = datetime.strptime(self.store.get_events(limit=1)[0][0], "%Y-%m-%d %H:%M:%S")
        perf_rows = [
            ((event_stamp + timedelta(seconds=121)).strftime("%Y-%m-%d %H:%M:%S"), 99.0, 99.0, 99.0),
            ((event_stamp - timedelta(seconds=120)).strftime("%Y-%m-%d %H:%M:%S"), 20.0, 40.0, 50.0),
            ((event_stamp - timedelta(seconds=121)).strftime("%Y-%m-%d %H:%M:%S"), 99.0, 99.0, 99.0),
            ((event_stamp + timedelta(seconds=120)).strftime("%Y-%m-%d %H:%M:%S"), 40.0, 60.0, 50.0),
        ]
        traffic_rows = [
            ((event_stamp + timedelta(seconds=120)).strftime("%Y-%m-%d %H:%M:%S"), 4096.0, 2048.0, 2000, 1000),
            ((event_stamp - timedelta(seconds=125)).strftime("%Y-%m-%d %H:%M:%S"), 99999.0, 99999.0, 1000, 500),
            ((event_stamp - timedelta(seconds=120)).strftime("%Y-%m-%d %H:%M:%S"), 2048.0, 1024.0, 1000, 500),
        ]

        correlations = IntelligenceEngine(self.store).correlate_events(
            hours=24, performance=perf_rows, traffic=traffic_rows
        )
        matched = [c for c in correlations if c["category"] == "BOUNDARY"]
        self.assertEqual(len(matched), 1)
        self.assertIn("CPU 30.0% / RAM 50.0%", matched[0]["context"])
        self.assertIn("3.0 KB/s", matched[0]["context"])

    def _make_intelligence_harness(self):
        tab = IntelligenceTab.__new__(IntelligenceTab)
        tab.engine = IntelligenceEngine(self.store)
        tab.hostname = "TEST-HOST"
        tab.snapshot = None
        tab.cards = {k: mock.Mock() for k in ("cpu", "memory", "download", "upload")}
        tab.status = mock.Mock()
        tab.output = mock.Mock()
        tab.performance_canvas = mock.Mock()
        tab.traffic_canvas = mock.Mock()
        tab._result_queue = queue.Queue()
        tab._refreshing = False
        tab._request_seq = 0
        tab._latest_applied_seq = 0
        tab._closing = False
        tab._after_ids = {}
        tab._next_job = 0

        def fake_after(_delay, _cb):
            tab._next_job += 1
            return f"job_{tab._next_job}"

        tab.after = mock.Mock(side_effect=fake_after)
        tab.after_cancel = mock.Mock()
        tab.winfo_exists = mock.Mock(return_value=True)
        tab._render_correlations = mock.Mock()
        tab._draw_performance = mock.Mock()
        tab._draw_traffic = mock.Mock()
        return tab

    def test_19_intelligence_overlapping_refresh_and_worker_exception(self):
        tab = self._make_intelligence_harness()
        with mock.patch("ui.intelligence.threading.Thread") as thread_cls:
            tab.refresh()
            tab.refresh()
            thread_cls.assert_called_once()
            self.assertTrue(thread_cls.call_args.kwargs.get("daemon"))
            self.assertEqual(tab._request_seq, 1)
            self.assertTrue(tab._refreshing)

        with mock.patch.object(tab.engine, "build_snapshot", side_effect=RuntimeError("db locked")):
            tab._refresh_worker(1)
        tab._poll_refresh_results()

        self.assertFalse(tab._refreshing)
        self.assertIn("Analysis unavailable: db locked", tab.status.configure.call_args.kwargs["text"])

    def test_20_intelligence_stale_result_ignored_and_export_during_refresh(self):
        tab = self._make_intelligence_harness()
        old_snap = {
            "hours": 24, "performance": [], "traffic": [],
            "resource_stats": {"cpu": {"average": 1.0, "peak": 1.0, "latest": 1.0}, "memory": {"average": 1.0, "peak": 1.0, "latest": 1.0}, "disk": {"average": 1.0, "peak": 1.0, "latest": 1.0}},
            "traffic_stats": {"download": {"average": 0.0, "peak": 0.0, "latest": 0.0}, "upload": {"average": 0.0, "peak": 0.0, "latest": 0.0}},
            "resource_comparisons": {}, "correlations": [], "sample_counts": {"performance": 0, "traffic": 0},
            "event_count": 0, "generated_at": datetime.now(),
        }
        fresh_snap = dict(old_snap, event_count=42)

        with mock.patch("ui.intelligence.threading.Thread"):
            tab.refresh()
            self.assertEqual(tab._request_seq, 1)

        tab._request_seq = 2
        tab._result_queue.put((1, old_snap, None))
        tab._result_queue.put((2, fresh_snap, None))
        tab._poll_refresh_results()
        self.assertIs(tab.snapshot, fresh_snap)

        tab._result_queue.put((1, old_snap, None))
        tab._poll_refresh_results()
        self.assertIs(tab.snapshot, fresh_snap)

        export_tab = self._make_intelligence_harness()
        with mock.patch("ui.intelligence.threading.Thread"):
            export_tab.refresh()
        self.assertIsNone(export_tab.snapshot)

        export_path = Path(self.temp_dir.name) / "intel_export.txt"
        archive_dir = Path(self.temp_dir.name) / "intel_archive"
        with mock.patch("ui.intelligence.filedialog.asksaveasfilename", return_value=str(export_path)), \
                mock.patch("ui.intelligence.messagebox.showinfo"), \
                mock.patch("core.reports.ARCHIVE_DIR", archive_dir):
            export_tab.export_report()

        self.assertTrue(export_path.exists())
        self.assertIsNotNone(export_tab.snapshot)
        exported_snapshot = export_tab.snapshot
        export_tab._result_queue.put((1, old_snap, None))
        export_tab._poll_refresh_results()
        self.assertIs(export_tab.snapshot, exported_snapshot)

    def test_21_shutdown_timer_cancellation_and_closing_guards(self):
        app = self._make_app_harness()
        app._after_jobs = {}
        app.intelligence_tab = mock.Mock()
        app.destroy = mock.Mock()

        jobs = iter(["job_1", "job_2", "job_3"])
        app.after = mock.Mock(side_effect=lambda _d, _cb: next(jobs))
        app.after_cancel = mock.Mock(side_effect=[RuntimeError("already fired"), None])

        app._schedule("monitor", 2000, app._tick_monitor)
        app._schedule("monitor", 2000, app._tick_monitor)
        app._schedule("clock", 1000, app._set_clock)
        self.assertEqual(app._after_jobs, {"monitor": "job_2", "clock": "job_3"})

        app._on_close()
        self.assertTrue(app.closing)
        self.assertEqual(app._after_jobs, {})
        app.intelligence_tab.shutdown.assert_called_once()
        app.destroy.assert_called_once()

        app.after.reset_mock()
        self.assertIsNone(app._schedule("clock", 1000, app._set_clock))
        app._tick_monitor()
        app._tick_security_health()
        app._auto_refresh_connections()
        app._set_clock()
        app._poll_workers()
        with mock.patch("ui.app.threading.Thread") as thread_cls:
            app._refresh_connections()
            thread_cls.assert_not_called()
        app.after.assert_not_called()

        root = ctk.CTk()
        root.withdraw()
        try:
            with mock.patch("ui.intelligence.threading.Thread"):
                intel = IntelligenceTab(root, self.store, "TEST-PC")
            self.assertIn("poll", intel._after_ids)
            intel.after_cancel = mock.Mock(side_effect=RuntimeError("cancel failed"))
            intel.shutdown()
            self.assertTrue(intel._closing)
            self.assertEqual(intel._after_ids, {})
            with mock.patch("ui.intelligence.threading.Thread") as thread_cls:
                intel.refresh()
                thread_cls.assert_not_called()
        finally:
            for job in root.tk.call("after", "info"):
                root.after_cancel(job)
            root.destroy()


if __name__ == "__main__":
    unittest.main()
