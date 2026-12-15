"""Main SENTINEL application window and tab orchestration."""
import customtkinter as ctk
import threading
import queue
import socket
from datetime import datetime

from core.monitor import NetworkMonitor, get_connections, get_interfaces, format_bytes
from core.analytics import TrafficHistory
from core.database import EventStore
from core.dns_tools import lookup_host
from core.security import get_system_health, ConnectionChangeTracker
from core.settings import load_settings, save_settings
from .intelligence import IntelligenceTab
from . import theme
from .dashboard import DashboardTab
from .connections import ConnectionsTab
from .dns_panel import DNSTab
from .interfaces import InterfacesTab
from .events import EventsTab
from .security import SecurityTab
from .command_center import CommandCenterTab
from .report_archive import ReportArchiveTab
from .diagnostics import DiagnosticsTab

class SentinelApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("PROJECT SENTINEL PRO | Network Intelligence Centre")
        self.geometry("1280x860")
        self.minsize(1020, 700)
        self.configure(fg_color=theme.BG)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.monitor = NetworkMonitor()
        self.history = TrafficHistory(max_points=60)
        self.store = EventStore()
        self.settings = load_settings()
        self.worker_queue = queue.Queue()
        self.closing = False
        self._after_jobs = {}
        self.hostname = socket.gethostname()
        self.change_tracker = ConnectionChangeTracker()
        self.connections_loading = False
        self._connections_refresh_manual = False
        self.last_resource_alerts = set()
        self.last_connection_notices = set()
        self.latest_snapshot = None
        self.latest_health = {"cpu": 0.0, "memory": 0.0, "disk": 0.0}
        self.last_traffic_persist = None
        self.last_performance_persist = None

        self._build()
        self._bind_shortcuts()
        self.store.add_event("SYSTEM", "SENTINEL PRO Final Release started.")
        self.events_tab.refresh()
        self.command_tab.refresh_events()
        self._refresh_interfaces()
        self._tick_monitor()
        self._tick_security_health()
        self._auto_refresh_connections()
        self._poll_workers()
        self._set_clock()

    def _build(self):
        header = ctk.CTkFrame(self, fg_color=theme.PANEL, corner_radius=0, height=76)
        header.pack(fill="x")
        header.pack_propagate(False)
        left = ctk.CTkFrame(header, fg_color="transparent")
        left.pack(side="left", padx=22, pady=12)
        brand_row = ctk.CTkFrame(left, fg_color="transparent")
        brand_row.pack(anchor="w")
        ctk.CTkLabel(brand_row, text="SENTINEL", font=ctk.CTkFont(size=24, weight="bold"), text_color=theme.GREEN).pack(side="left")
        ctk.CTkLabel(brand_row, text="  PRO", font=ctk.CTkFont(size=11, weight="bold"), text_color=theme.CYAN).pack(side="left", pady=(7, 0))
        ctk.CTkLabel(left, text="NETWORK INTELLIGENCE CENTRE  /  FINAL RELEASE", font=ctk.CTkFont(size=9, weight="bold"), text_color=theme.MUTED).pack(anchor="w")
        right = ctk.CTkFrame(header, fg_color="transparent")
        right.pack(side="right", padx=22)
        self.clock_label = ctk.CTkLabel(right, text="", font=ctk.CTkFont(size=12, weight="bold"), text_color=theme.TEXT)
        self.clock_label.pack(anchor="e")
        ctk.CTkLabel(right, text=f"DEVICE: {self.hostname}", text_color=theme.MUTED, font=ctk.CTkFont(size=9)).pack(anchor="e")
        action_row = ctk.CTkFrame(right, fg_color="transparent")
        action_row.pack(anchor="e", pady=(5, 0))
        ctk.CTkButton(
            action_row, text="REFRESH", width=86, height=27,
            corner_radius=8, fg_color=theme.PANEL_ALT,
            hover_color=theme.BORDER, text_color=theme.CYAN,
            font=ctk.CTkFont(size=10, weight="bold"),
            command=self._refresh_all
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            action_row, text="ABOUT", width=70, height=27,
            corner_radius=8, fg_color=theme.PANEL_ALT,
            hover_color=theme.BORDER, text_color=theme.TEXT,
            font=ctk.CTkFont(size=10, weight="bold"),
            command=self._show_about
        ).pack(side="left")

        self.tabs = ctk.CTkTabview(self, fg_color=theme.BG, segmented_button_fg_color=theme.PANEL, segmented_button_selected_color="#176B55", segmented_button_selected_hover_color="#20876A")
        self.tabs.pack(fill="both", expand=True, padx=12, pady=12)
        tab_names = ["Command Centre", "Overview", "Connections", "DNS Explorer", "Interfaces", "Event History", "Security Intelligence", "Intelligence Engine", "Report Archive", "Diagnostics"]
        for name in tab_names:
            self.tabs.add(name)

        self.command_tab = CommandCenterTab(
            self.tabs.tab("Command Centre"), self.store, self.settings,
            self._save_threshold, self._report_data)
        self.command_tab.pack(fill="both", expand=True)
        self.dashboard = DashboardTab(self.tabs.tab("Overview"))
        self.dashboard.pack(fill="both", expand=True)
        self.connections_tab = ConnectionsTab(self.tabs.tab("Connections"), self._refresh_connections)
        self.connections_tab.pack(fill="both", expand=True)
        self.dns_tab = DNSTab(self.tabs.tab("DNS Explorer"), self._start_dns_lookup)
        self.dns_tab.pack(fill="both", expand=True)
        self.interfaces_tab = InterfacesTab(self.tabs.tab("Interfaces"), self._refresh_interfaces)
        self.interfaces_tab.pack(fill="both", expand=True)
        self.events_tab = EventsTab(self.tabs.tab("Event History"), self.store)
        self.events_tab.pack(fill="both", expand=True)
        self.security_tab = SecurityTab(self.tabs.tab("Security Intelligence"), self._refresh_security_health)
        self.security_tab.pack(fill="both", expand=True)
        self.intelligence_tab = IntelligenceTab(self.tabs.tab("Intelligence Engine"), self.store, self.hostname)
        self.intelligence_tab.pack(fill="both", expand=True)
        self.archive_tab = ReportArchiveTab(self.tabs.tab("Report Archive"))
        self.archive_tab.pack(fill="both", expand=True)
        self.diagnostics_tab = DiagnosticsTab(self.tabs.tab("Diagnostics"))
        self.diagnostics_tab.pack(fill="both", expand=True)

        footer = ctk.CTkFrame(self, fg_color=theme.PANEL, corner_radius=0, height=28)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)
        ctk.CTkLabel(footer, text="LOCAL DEVICE MONITORING  •  READ-ONLY  •  SQLITE INTELLIGENCE HISTORY", text_color=theme.MUTED, font=ctk.CTkFont(size=9)).pack(side="left", padx=16, pady=5)
        self.footer_status = ctk.CTkLabel(footer, text="SYSTEM ONLINE", text_color=theme.GREEN, font=ctk.CTkFont(size=9, weight="bold"))
        self.footer_status.pack(side="right", padx=16, pady=5)

    def _bind_shortcuts(self):
        """Register simple keyboard shortcuts for faster navigation."""
        for number, name in enumerate(
            ["Command Centre", "Overview", "Connections", "DNS Explorer",
             "Interfaces", "Event History", "Security Intelligence",
             "Intelligence Engine", "Report Archive", "Diagnostics"], start=1
        ):
            shortcut = str(number) if number < 10 else "0"
            self.bind("<Control-Key-%s>" % shortcut,
                      lambda _event, tab_name=name: self.tabs.set(tab_name))
        self.bind("<F5>", lambda _event: self._refresh_all())
        self.bind("<Control-r>", lambda _event: self._refresh_all())

    def _refresh_all(self):
        """Refresh local interfaces, connections and security information."""
        if self.closing:
            return
        self._refresh_connections()
        self._refresh_interfaces()
        self._refresh_security_health()
        self.footer_status.configure(
            text="REFRESH REQUESTED", text_color=theme.CYAN
        )

    def _show_about(self):
        """Display project scope and privacy information."""
        window = ctk.CTkToplevel(self)
        window.title("About PROJECT SENTINEL")
        window.geometry("470x360")
        window.resizable(False, False)
        window.configure(fg_color=theme.BG)
        window.transient(self)
        window.grab_set()

        panel = ctk.CTkFrame(
            window, fg_color=theme.PANEL, corner_radius=16,
            border_width=1, border_color=theme.BORDER
        )
        panel.pack(fill="both", expand=True, padx=18, pady=18)
        ctk.CTkLabel(
            panel, text="SENTINEL PRO",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=theme.GREEN
        ).pack(anchor="w", padx=20, pady=(20, 4))
        ctk.CTkLabel(
            panel, text="NETWORK INTELLIGENCE CENTRE  •  FINAL RELEASE",
            font=ctk.CTkFont(size=9, weight="bold"),
            text_color=theme.CYAN
        ).pack(anchor="w", padx=20, pady=(0, 16))
        description = (
            "A local, read-only monitoring dashboard for this computer.\n\n"
            "SENTINEL displays network traffic, local connection records, "
            "network interfaces, system resource usage and locally stored "
            "event history.\n\n"
            "Privacy: data and reports remain on this device. SENTINEL does "
            "not scan other devices or upload telemetry.\n\n"
            "Educational monitoring software — not antivirus software and "
            "not a guaranteed intrusion detector."
        )
        ctk.CTkLabel(
            panel, text=description, justify="left",
            wraplength=390, text_color=theme.TEXT,
            font=ctk.CTkFont(size=12)
        ).pack(fill="x", padx=20)
        ctk.CTkButton(
            panel, text="CLOSE", command=window.destroy,
            width=100, height=32, fg_color="#176B55",
            hover_color="#20876A"
        ).pack(anchor="e", padx=20, pady=18)

    def _save_threshold(self, value):
        self.settings = save_settings({"alert_threshold": value})
        self.store.add_event("SETTINGS", f"Resource alert threshold set to {value}%.")
        self.events_tab.refresh()
        self.command_tab.refresh_events()
        return self.settings

    def _report_data(self):
        snapshot = self.latest_snapshot or {
            "session_received": 0, "session_sent": 0,
            "download_rate": 0, "upload_rate": 0
        }
        return {
            "hostname": self.hostname,
            "health": dict(self.latest_health),
            "received": format_bytes(snapshot["session_received"]),
            "sent": format_bytes(snapshot["session_sent"]),
            "download": format_bytes(snapshot["download_rate"]) + "/s",
            "upload": format_bytes(snapshot["upload_rate"]) + "/s",
            "threshold": self.settings["alert_threshold"],
            "events": self.store.get_events(limit=100)
        }

    def _tick_monitor(self):
        if self.closing:
            return
        snapshot = None
        try:
            snapshot = self.monitor.sample()
            self.latest_snapshot = snapshot
            self.history.add(snapshot["download_rate"], snapshot["upload_rate"])
            self.dashboard.update_data(snapshot, self.history.values(), self.history.averages())
        except Exception as exc:
            self.footer_status.configure(text="MONITOR WARNING", text_color=theme.ORANGE)
            self.store.add_event("MONITOR", str(exc), "WARNING")
        if snapshot is not None:
            now = datetime.now()
            if self.last_traffic_persist is None or (now - self.last_traffic_persist).total_seconds() >= 10:
                try:
                    self.store.add_traffic_sample(
                        snapshot["timestamp"], snapshot["download_rate"], snapshot["upload_rate"],
                        snapshot["total_received"], snapshot["total_sent"]
                    )
                    self.last_traffic_persist = now
                except Exception as exc:
                    self.store.add_event("INTELLIGENCE", "Traffic history could not be saved: {}".format(exc), "WARNING")
        self._schedule("monitor", 2000, self._tick_monitor)

    def _refresh_connections(self, manual=True):
        if self.connections_loading or self.closing:
            return
        self.connections_loading = True
        self._connections_refresh_manual = bool(manual)
        self.footer_status.configure(text="LOADING CONNECTIONS…", text_color=theme.ORANGE)
        threading.Thread(target=self._connections_worker, daemon=True).start()

    def _connections_worker(self):
        try:
            records, warning = get_connections()
            self.worker_queue.put(("connections", (records, warning)))
        except Exception as exc:
            self.worker_queue.put(("connections_error", f"Connection refresh failed: {exc}"))

    def _refresh_interfaces(self):
        if self.closing:
            return
        threading.Thread(target=self._interfaces_worker, daemon=True).start()

    def _interfaces_worker(self):
        try:
            result = get_interfaces()
            self.worker_queue.put(("interfaces", result))
        except Exception as exc:
            self.worker_queue.put(("worker_error", f"Interface refresh failed: {exc}"))

    def _start_dns_lookup(self):
        hostname = self.dns_tab.hostname()
        if not hostname:
            self.dns_tab.show_result("Please enter a hostname, for example example.com.")
            return
        self.dns_tab.set_busy(True)
        self.dns_tab.show_result(f"Resolving {hostname}…")
        threading.Thread(target=self._dns_worker, args=(hostname,), daemon=True).start()

    def _dns_worker(self, hostname):
        try:
            addresses = lookup_host(hostname)
            self.worker_queue.put(("dns", (hostname, addresses, None)))
        except Exception as exc:
            self.worker_queue.put(("dns", (hostname, [], str(exc))))

    def _poll_workers(self):
        if self.closing:
            return
        try:
            while True:
                kind, payload = self.worker_queue.get_nowait()
                if kind == "connections":
                    self.connections_loading = False
                    is_manual = getattr(self, "_connections_refresh_manual", False)
                    self._connections_refresh_manual = False
                    records, warning = payload
                    self.connections_tab.set_records(records, warning)
                    self.footer_status.configure(
                        text="SYSTEM ONLINE" if not warning else "CONNECTIONS WARNING",
                        text_color=theme.GREEN if not warning else theme.ORANGE,
                    )
                    logged = False
                    if is_manual:
                        self.store.add_event("CONNECTIONS", f"Loaded {len(records)} local connection record(s).")
                        logged = True
                    elif warning:
                        self.store.add_event("CONNECTIONS", warning, "WARNING")
                        logged = True
                    if self._handle_connection_changes(records, warning=warning):
                        logged = True
                    if logged:
                        self.events_tab.refresh()
                        self.command_tab.refresh_events()
                elif kind == "connections_error":
                    self.connections_loading = False
                    self._connections_refresh_manual = False
                    self.footer_status.configure(text="WORKER WARNING", text_color=theme.ORANGE)
                    if self.connections_tab.status is not None:
                        self.connections_tab.status.configure(text=payload)
                    self.security_tab.set_status(payload)
                    self.store.add_event("CONNECTIONS", payload, "WARNING")
                    self.events_tab.refresh()
                    self.command_tab.refresh_events()
                elif kind == "interfaces":
                    self.interfaces_tab.set_interfaces(payload)
                elif kind == "dns":
                    hostname, addresses, error = payload
                    self.dns_tab.set_busy(False)
                    if error:
                        message = f"DNS lookup for {hostname} failed.\n\n{error}"
                        self.store.add_event("DNS", f"Lookup failed for {hostname}: {error}", "WARNING")
                    else:
                        message = f"DNS lookup completed for: {hostname}\n\n" + "\n".join(f"• {address}" for address in addresses)
                        self.store.add_event("DNS", f"Resolved {hostname} to {len(addresses)} address(es).")
                    self.dns_tab.show_result(message)
                    self.events_tab.refresh()
                    self.command_tab.refresh_events()
                elif kind == "worker_error":
                    self.footer_status.configure(text="WORKER WARNING", text_color=theme.ORANGE)
                    self.store.add_event("SYSTEM", payload, "WARNING")
                    self.events_tab.refresh()
                    self.command_tab.refresh_events()
        except queue.Empty:
            pass
        self._schedule("poll_workers", 150, self._poll_workers)

    @staticmethod
    def _format_connection_signature(entry):
        """Format a ConnectionChangeTracker signature tuple for display."""
        protocol, local, remote, status, pid = entry
        return f"{protocol} {local} -> {remote} ({status}, PID {pid})"

    def _handle_connection_changes(self, records, warning=None):
        """Compare connection snapshots and publish non-duplicate security notices."""
        if warning and not records:
            self.security_tab.set_status(warning)
            return False
        changes = self.change_tracker.compare(records)
        if changes["first_sample"]:
            self.security_tab.set_status(
                f"Baseline captured: monitoring {len(records)} local connection(s)."
            )
            return False

        new_items = changes["new"]
        ended_items = changes["ended"]
        if not new_items and not ended_items:
            self.security_tab.set_status(
                f"No connection changes since last check ({len(records)} active)."
            )
            return False

        stamp = datetime.now().strftime("%H:%M:%S")
        pending_notices = []
        for entry in new_items[:10]:
            pending_notices.append(("New connection", self._format_connection_signature(entry)))
        if len(new_items) > 10:
            pending_notices.append(("New connection", f"...and {len(new_items) - 10} more new connection(s)."))
        for entry in ended_items[:10]:
            pending_notices.append(("Connection ended", self._format_connection_signature(entry)))
        if len(ended_items) > 10:
            pending_notices.append(("Connection ended", f"...and {len(ended_items) - 10} more ended connection(s)."))

        if len(self.last_connection_notices) > 500:
            self.last_connection_notices.clear()

        added = False
        for kind, detail in pending_notices:
            notice_key = (kind, detail)
            if notice_key in self.last_connection_notices:
                continue
            self.last_connection_notices.add(notice_key)
            opposite_kind = "Connection ended" if kind == "New connection" else "New connection"
            self.last_connection_notices.discard((opposite_kind, detail))
            self.security_tab.add_notice(stamp, kind, detail)
            self.store.add_event("CONNECTION_CHANGE", f"{kind}: {detail}", "NOTICE")
            added = True

        self.security_tab.set_status(
            f"Last check: {len(new_items)} new, {len(ended_items)} ended ({len(records)} active)."
        )
        return added

    def _refresh_security_health(self):
        self._tick_security_health(force=True)

    def _tick_security_health(self, force=False):
        if self.closing:
            return
        try:
            health = get_system_health()
            self.latest_health = health
            self.security_tab.update_health(health)
            now = datetime.now()
            if self.last_performance_persist is None or (now - self.last_performance_persist).total_seconds() >= 10:
                self.store.add_performance_sample(health["timestamp"], health["cpu"], health["memory"], health["disk"])
                self.last_performance_persist = now
                try:
                    if self.tabs.get() == "Intelligence Engine":
                        self.intelligence_tab.refresh()
                except Exception:
                    pass
            self.command_tab.update_health(health)
            threshold = self.settings["alert_threshold"]
            current = set()
            for key, label in (("cpu", "CPU"), ("memory", "memory"), ("disk", "system disk")):
                if health[key] >= threshold:
                    current.add(key)
                    if key not in self.last_resource_alerts:
                        message = f"{label} usage reached {health[key]:.1f}% (notice threshold: {threshold}%)."
                        self.store.add_event("RESOURCE", message, "NOTICE")
                        self.security_tab.add_notice(
                            health["timestamp"].strftime("%H:%M:%S"),
                            "High resource usage", message)
                        self.command_tab.refresh_events()
                        self.events_tab.refresh()
            self.last_resource_alerts = current
        except Exception as exc:
            self.store.add_event("SYSTEM", f"Health check failed: {exc}", "WARNING")
        if not force:
            self._schedule("security_health", 3000, self._tick_security_health)

    def _auto_refresh_connections(self):
        if self.closing:
            return
        self._refresh_connections(manual=False)
        self._schedule("auto_connections", 30000, self._auto_refresh_connections)

    def _set_clock(self):
        if self.closing:
            return
        self.clock_label.configure(text=datetime.now().strftime("%A  |  %d %b %Y  |  %I:%M:%S %p"))
        self._schedule("clock", 1000, self._set_clock)

    def _schedule(self, key, delay_ms, callback):
        """Schedule an after() callback while tracking its ID for safe shutdown."""
        if self.closing:
            return None
        self._cancel_scheduled(key)
        try:
            job_id = self.after(delay_ms, callback)
        except Exception:
            return None
        self._after_jobs[key] = job_id
        return job_id

    def _cancel_scheduled(self, key):
        """Cancel a tracked after() callback safely."""
        job_id = self._after_jobs.pop(key, None)
        if job_id is None:
            return
        try:
            self.after_cancel(job_id)
        except Exception:
            pass

    def _cancel_all_scheduled(self):
        """Cancel all tracked pending after() callbacks safely."""
        for key in list(self._after_jobs):
            self._cancel_scheduled(key)

    def _on_close(self):
        self.closing = True
        self._cancel_all_scheduled()
        intelligence_tab = getattr(self, "intelligence_tab", None)
        if intelligence_tab is not None and hasattr(intelligence_tab, "shutdown"):
            try:
                intelligence_tab.shutdown()
            except Exception:
                pass
        try:
            self.destroy()
        except Exception:
            pass
