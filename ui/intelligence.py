"""Final-release intelligence dashboard for persistent local telemetry."""
import queue
import threading
import tkinter as tk
import customtkinter as ctk
from tkinter import filedialog, messagebox
from . import theme
from core.intelligence import IntelligenceEngine, format_intelligence_report
from core.reports import archive_report


class IntelligenceTab(ctk.CTkFrame):
    def __init__(self, master, store, hostname):
        super().__init__(master, fg_color="transparent")
        self.engine = IntelligenceEngine(store)
        self.hostname = hostname
        self.snapshot = None
        self.cards = {}
        self._result_queue = queue.Queue()
        self._refreshing = False
        self._request_seq = 0
        self._latest_applied_seq = 0
        self._closing = False
        self._after_ids = {}
        self._build()
        self.refresh()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(16, 8))
        ctk.CTkLabel(top, text="INTELLIGENCE ENGINE", font=ctk.CTkFont(size=21, weight="bold"), text_color=theme.TEXT).pack(side="left")
        ctk.CTkButton(top, text="Refresh analysis", command=self.refresh, width=130).pack(side="right", padx=(8, 0))
        ctk.CTkButton(top, text="Export intelligence report", command=self.export_report, width=175, fg_color=theme.GREEN, text_color="#062018", hover_color="#1DBB82").pack(side="right")
        ctk.CTkLabel(self, text="Persistent local performance history, traffic trends and time-based event context. Correlation is observational, not proof of cause.", text_color=theme.MUTED, wraplength=1000, justify="left").pack(anchor="w", padx=20, pady=(0, 8))

        card_row = ctk.CTkFrame(self, fg_color="transparent")
        card_row.pack(fill="x", padx=12)
        specs = [
            ("cpu", "CPU AVG / PEAK", theme.CYAN),
            ("memory", "RAM AVG / PEAK", theme.GREEN),
            ("download", "DOWNLOAD AVG", theme.CYAN),
            ("upload", "UPLOAD AVG", theme.ORANGE),
        ]
        for key, label, color in specs:
            card = ctk.CTkFrame(card_row, fg_color=theme.PANEL, corner_radius=12, border_width=1, border_color=theme.BORDER)
            card.pack(side="left", fill="both", expand=True, padx=6, pady=5)
            ctk.CTkLabel(card, text=label, text_color=theme.MUTED, font=ctk.CTkFont(size=10, weight="bold")).pack(anchor="w", padx=12, pady=(11, 3))
            value = ctk.CTkLabel(card, text="Collecting…", text_color=color, font=ctk.CTkFont(size=17, weight="bold"))
            value.pack(anchor="w", padx=12, pady=(0, 11))
            self.cards[key] = value

        graph_row = ctk.CTkFrame(self, fg_color="transparent")
        graph_row.pack(fill="both", expand=True, padx=18, pady=(8, 6))
        performance_panel = ctk.CTkFrame(graph_row, fg_color=theme.PANEL, corner_radius=12, border_width=1, border_color=theme.BORDER)
        performance_panel.pack(side="left", fill="both", expand=True, padx=(0, 5))
        traffic_panel = ctk.CTkFrame(graph_row, fg_color=theme.PANEL, corner_radius=12, border_width=1, border_color=theme.BORDER)
        traffic_panel.pack(side="left", fill="both", expand=True, padx=(5, 0))
        ctk.CTkLabel(performance_panel, text="PERSISTENT RESOURCE HISTORY", text_color=theme.TEXT, font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", padx=12, pady=(10, 2))
        ctk.CTkLabel(performance_panel, text="CPU cyan  •  RAM green  •  disk orange (%)", text_color=theme.MUTED, font=ctk.CTkFont(size=10)).pack(anchor="w", padx=12)
        self.performance_canvas = tk.Canvas(performance_panel, height=165, bg=theme.PANEL, highlightthickness=0)
        self.performance_canvas.pack(fill="both", expand=True, padx=8, pady=8)
        ctk.CTkLabel(traffic_panel, text="NETWORK TRAFFIC HISTORY", text_color=theme.TEXT, font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", padx=12, pady=(10, 2))
        ctk.CTkLabel(traffic_panel, text="Download green  •  upload blue (KB/s)", text_color=theme.MUTED, font=ctk.CTkFont(size=10)).pack(anchor="w", padx=12)
        self.traffic_canvas = tk.Canvas(traffic_panel, height=165, bg=theme.PANEL, highlightthickness=0)
        self.traffic_canvas.pack(fill="both", expand=True, padx=8, pady=8)

        bottom = ctk.CTkFrame(self, fg_color=theme.PANEL, corner_radius=12, border_width=1, border_color=theme.BORDER)
        bottom.pack(fill="both", expand=True, padx=18, pady=(4, 14))
        ctk.CTkLabel(bottom, text="EVENT CORRELATION & COMPARISON", text_color=theme.TEXT, font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", padx=13, pady=(10, 4))
        self.status = ctk.CTkLabel(bottom, text="Waiting for samples…", text_color=theme.MUTED, anchor="w")
        self.status.pack(fill="x", padx=13, pady=(0, 4))
        self.output = ctk.CTkTextbox(bottom, height=115, fg_color=theme.PANEL_ALT, text_color=theme.TEXT, wrap="word")
        self.output.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.output.configure(state="disabled")

    def _schedule(self, key, delay_ms, callback):
        """Schedule an after() callback while tracking its ID for safe teardown."""
        if self._closing:
            return None
        self._cancel_timer(key)
        try:
            job_id = self.after(delay_ms, callback)
        except Exception:
            return None
        self._after_ids[key] = job_id
        return job_id

    def _cancel_timer(self, key):
        """Cancel a tracked after() callback safely."""
        job_id = self._after_ids.pop(key, None)
        if job_id is None:
            return
        try:
            self.after_cancel(job_id)
        except Exception:
            pass

    def shutdown(self):
        """Stop background UI polling and cancel pending after() callbacks."""
        self._closing = True
        self._refreshing = False
        for key in list(self._after_ids):
            self._cancel_timer(key)

    def destroy(self):
        self.shutdown()
        try:
            super().destroy()
        except tk.TclError:
            pass

    def refresh(self):
        """Start an asynchronous snapshot refresh on a daemon worker thread."""
        if self._closing or self._refreshing:
            return
        self._refreshing = True
        self._request_seq += 1
        seq = self._request_seq
        self.status.configure(text="Refreshing 24-hour analysis…")
        threading.Thread(target=self._refresh_worker, args=(seq,), daemon=True).start()
        self._schedule("poll", 50, self._poll_refresh_results)

    def _refresh_worker(self, seq):
        """Compute intelligence snapshot off the Tkinter main thread."""
        try:
            snapshot = self.engine.build_snapshot(hours=24)
            self._result_queue.put((seq, snapshot, None))
        except Exception as exc:
            self._result_queue.put((seq, None, exc))

    def _drain_refresh_queue(self):
        """Process queued worker results on the main thread, ignoring stale items."""
        latest_item = None
        while True:
            try:
                item = self._result_queue.get_nowait()
            except queue.Empty:
                break
            seq, snapshot, error = item
            if seq == self._request_seq:
                self._refreshing = False
            if seq < self._request_seq or seq < self._latest_applied_seq:
                continue
            latest_item = (seq, snapshot, error)

        if latest_item is None:
            return
        seq, snapshot, error = latest_item
        self._latest_applied_seq = seq
        self._refreshing = False
        if error is not None:
            self.status.configure(text="Analysis unavailable: {}".format(error))
            return
        self._apply_snapshot(snapshot)

    def _poll_refresh_results(self):
        """Poll the worker result queue via after() until refresh finishes."""
        self._after_ids.pop("poll", None)
        if self._closing:
            return
        try:
            if not self.winfo_exists():
                self.shutdown()
                return
        except Exception:
            self.shutdown()
            return
        self._drain_refresh_queue()
        if self._refreshing and not self._closing:
            self._schedule("poll", 50, self._poll_refresh_results)

    def _apply_snapshot(self, snapshot):
        """Render a computed snapshot onto UI widgets on the main thread."""
        self.snapshot = snapshot
        resources = self.snapshot["resource_stats"]
        traffic = self.snapshot["traffic_stats"]
        self.cards["cpu"].configure(text=("{:.1f}% / {:.1f}%".format(resources["cpu"]["average"], resources["cpu"]["peak"]) if self.snapshot["performance"] else "Collecting…"))
        self.cards["memory"].configure(text=("{:.1f}% / {:.1f}%".format(resources["memory"]["average"], resources["memory"]["peak"]) if self.snapshot["performance"] else "Collecting…"))
        self.cards["download"].configure(text=("{:.1f} KB/s".format(traffic["download"]["average"] / 1024.0) if self.snapshot["traffic"] else "Collecting…"))
        self.cards["upload"].configure(text=("{:.1f} KB/s".format(traffic["upload"]["average"] / 1024.0) if self.snapshot["traffic"] else "Collecting…"))
        self.status.configure(text="24-hour window | {} performance samples | {} traffic samples | {} correlated events".format(
            len(self.snapshot["performance"]), len(self.snapshot["traffic"]), len(self.snapshot["correlations"])))
        self._render_correlations()
        self._draw_performance()
        self._draw_traffic()

    def _render_correlations(self):
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        if not self.snapshot["performance"] and not self.snapshot["traffic"]:
            self.output.insert("end", "Persistent history is being collected. Leave SENTINEL running to build a useful trend baseline.\n")
        comparisons = self.snapshot["resource_comparisons"]
        for key, label in (("cpu", "CPU"), ("memory", "RAM"), ("disk", "Disk"), ("download", "Download"), ("upload", "Upload")):
            value = comparisons.get(key)
            if value is None:
                text = "previous-window comparison unavailable"
            else:
                text = "{:+.1f}% vs previous 24 hours".format(value)
            self.output.insert("end", "{}: {}\n".format(label, text))
        self.output.insert("end", "\nRECENT EVENT CONTEXT\n")
        for item in self.snapshot["correlations"][:8]:
            self.output.insert("end", "[{}] {} {} — {}\n  {}\n".format(
                item["timestamp"], item["severity"], item["category"], item["message"], item["context"]))
        if not self.snapshot["correlations"]:
            self.output.insert("end", "No events in the selected analysis window.\n")
        self.output.configure(state="disabled")

    def _draw_lines(self, canvas, series, maximum, labels):
        canvas.delete("all")
        width = max(canvas.winfo_width(), 280)
        height = max(canvas.winfo_height(), 130)
        left, right, top, bottom = 36, width - 12, 12, height - 22
        for fraction in (0, .25, .5, .75, 1):
            y = bottom - fraction * (bottom - top)
            canvas.create_line(left, y, right, y, fill=theme.BORDER, dash=(2, 4))
        canvas.create_text(3, top, text="{:.0f}".format(maximum), anchor="w", fill=theme.MUTED, font=("Segoe UI", 8))
        for values, color in series:
            if len(values) < 2:
                continue
            points = []
            for index, value in enumerate(values):
                x = left + index / max(1, len(values) - 1) * (right - left)
                y = bottom - min(max(float(value) / maximum, 0), 1) * (bottom - top)
                points.extend((x, y))
            canvas.create_line(*points, fill=color, width=2, smooth=True)
        if not any(values for values, _ in series):
            canvas.create_text((left + right) / 2, (top + bottom) / 2, text="Collecting persistent samples…", fill=theme.MUTED)
        canvas.create_text(left, height - 7, text=labels[0], anchor="w", fill=theme.MUTED, font=("Segoe UI", 8))
        canvas.create_text(right, height - 7, text=labels[1], anchor="e", fill=theme.MUTED, font=("Segoe UI", 8))

    @staticmethod
    def _display_rows(rows, maximum=600):
        if len(rows) <= maximum:
            return rows
        stride = max(1, len(rows) // maximum)
        sampled = rows[::stride]
        if sampled and sampled[-1] != rows[-1]:
            sampled.append(rows[-1])
        return sampled

    def _draw_performance(self):
        rows = self._display_rows(self.snapshot["performance"])
        cpu = [row[1] for row in rows]
        memory = [row[2] for row in rows]
        disk = [row[3] for row in rows]
        self._draw_lines(self.performance_canvas, [(cpu, theme.CYAN), (memory, theme.GREEN), (disk, theme.ORANGE)], 100.0, ("oldest", "latest"))

    def _draw_traffic(self):
        all_rows = self.snapshot["traffic"]
        rows = self._display_rows(all_rows)
        down = [row[1] / 1024.0 for row in rows]
        up = [row[2] / 1024.0 for row in rows]
        all_rates = [max(row[1], row[2]) / 1024.0 for row in all_rows]
        maximum = max(all_rates + [1.0])
        self._draw_lines(self.traffic_canvas, [(down, theme.GREEN), (up, theme.CYAN)], maximum, ("oldest", "latest"))

    def export_report(self):
        self._drain_refresh_queue()
        if self.snapshot is None:
            try:
                snapshot = self.engine.build_snapshot(hours=24)
                self._request_seq += 1
                self._latest_applied_seq = self._request_seq
                self._refreshing = False
                self._apply_snapshot(snapshot)
            except Exception as exc:
                messagebox.showerror("Intelligence report", "No analysis data is available yet: {}".format(exc))
                return
        if self.snapshot is None:
            messagebox.showerror("Intelligence report", "No analysis data is available yet.")
            return
        destination = filedialog.asksaveasfilename(
            title="Save SENTINEL intelligence report", defaultextension=".txt",
            initialfile="SENTINEL_Intelligence_Report.txt", filetypes=[("Text report", "*.txt")])
        if not destination:
            return
        try:
            content = format_intelligence_report(self.snapshot, self.hostname)
            with open(destination, "w", encoding="utf-8") as handle:
                handle.write(content)
            archived = archive_report(destination)
            messagebox.showinfo("Report generated", "Intelligence report saved.\n\nArchive copy:\n{}".format(archived))
        except (OSError, KeyError, TypeError, ValueError) as exc:
            messagebox.showerror("Report failed", str(exc))
