"""Phase 4 command centre: status overview, alert configuration and reports."""
import os
from datetime import datetime
import customtkinter as ctk
from tkinter import filedialog, messagebox
from . import theme
from core.reports import archive_report

class CommandCenterTab(ctk.CTkFrame):
    def __init__(self, master, store, settings, on_save_threshold, get_report_data):
        super().__init__(master, fg_color="transparent")
        self.store = store
        self.settings = settings
        self.on_save_threshold = on_save_threshold
        self.get_report_data = get_report_data
        self.metrics = {}
        self._build()

    def _build(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=18, pady=(16, 8))
        ctk.CTkLabel(header, text="SENTINEL COMMAND CENTRE", font=ctk.CTkFont(size=21, weight="bold"), text_color=theme.TEXT).pack(side="left")
        self.status = ctk.CTkLabel(header, text="● LOCAL MONITORING ACTIVE", text_color=theme.GREEN, font=ctk.CTkFont(size=11, weight="bold"))
        self.status.pack(side="right")

        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.pack(fill="x", padx=12)
        for key, title, color in [
            ("cpu", "CPU LOAD", theme.CYAN),
            ("memory", "MEMORY USED", theme.GREEN),
            ("disk", "SYSTEM DISK", theme.ORANGE),
            ("events", "RECORDED EVENTS", theme.TEXT),
        ]:
            card = ctk.CTkFrame(cards, fg_color=theme.PANEL, corner_radius=13, border_width=1, border_color=theme.BORDER)
            card.pack(side="left", fill="both", expand=True, padx=6, pady=5)
            ctk.CTkLabel(card, text=title, text_color=theme.MUTED, font=ctk.CTkFont(size=10, weight="bold")).pack(anchor="w", padx=13, pady=(12, 3))
            value = ctk.CTkLabel(card, text="—", text_color=color, font=ctk.CTkFont(size=23, weight="bold"))
            value.pack(anchor="w", padx=13, pady=(0, 12))
            self.metrics[key] = value

        middle = ctk.CTkFrame(self, fg_color="transparent")
        middle.pack(fill="both", expand=True, padx=12, pady=(10, 4))
        settings_panel = ctk.CTkFrame(middle, fg_color=theme.PANEL, corner_radius=13, border_width=1, border_color=theme.BORDER)
        settings_panel.pack(side="left", fill="both", expand=True, padx=6)
        ctk.CTkLabel(settings_panel, text="ALERT CONFIGURATION", font=ctk.CTkFont(size=14, weight="bold"), text_color=theme.TEXT).pack(anchor="w", padx=15, pady=(15, 5))
        ctk.CTkLabel(settings_panel, text="Create a notice when CPU, memory or disk usage reaches this level.", text_color=theme.MUTED, wraplength=390, justify="left").pack(anchor="w", padx=15, pady=(0, 12))
        self.threshold_var = ctk.StringVar(value=str(self.settings.get("alert_threshold", 90)))
        self.threshold_menu = ctk.CTkOptionMenu(settings_panel, values=[str(x) for x in (70, 75, 80, 85, 90, 95)], variable=self.threshold_var, width=150)
        self.threshold_menu.pack(anchor="w", padx=15, pady=(0, 10))
        ctk.CTkButton(settings_panel, text="Save alert threshold", command=self.save_threshold).pack(anchor="w", padx=15, pady=(0, 15))
        report_panel = ctk.CTkFrame(middle, fg_color=theme.PANEL, corner_radius=13, border_width=1, border_color=theme.BORDER)
        report_panel.pack(side="left", fill="both", expand=True, padx=6)
        ctk.CTkLabel(report_panel, text="REPORT GENERATOR", font=ctk.CTkFont(size=14, weight="bold"), text_color=theme.TEXT).pack(anchor="w", padx=15, pady=(15, 5))
        ctk.CTkLabel(report_panel, text="Export a local text report containing system health, network session totals, settings and recent event history.", text_color=theme.MUTED, wraplength=390, justify="left").pack(anchor="w", padx=15, pady=(0, 14))
        ctk.CTkButton(report_panel, text="Generate security report", command=self.generate_report).pack(anchor="w", padx=15, pady=(0, 15))

        activity = ctk.CTkFrame(self, fg_color=theme.PANEL, corner_radius=13, border_width=1, border_color=theme.BORDER)
        activity.pack(fill="both", expand=True, padx=18, pady=(8, 16))
        ctk.CTkLabel(activity, text="RECENT ACTIVITY", font=ctk.CTkFont(size=13, weight="bold"), text_color=theme.TEXT).pack(anchor="w", padx=15, pady=(12, 5))
        self.activity_text = ctk.CTkTextbox(activity, height=125, fg_color=theme.PANEL_ALT, text_color=theme.TEXT, wrap="word")
        self.activity_text.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.refresh_events()

    def update_health(self, health):
        for key in ("cpu", "memory", "disk"):
            self.metrics[key].configure(text=f"{health[key]:.1f}%")
        self.metrics["events"].configure(text=str(len(self.store.get_events(limit=100000))))
        self.status.configure(text="● LOCAL MONITORING ACTIVE", text_color=theme.GREEN)

    def refresh_events(self):
        rows = self.store.get_events(limit=12)
        self.activity_text.configure(state="normal")
        self.activity_text.delete("1.0", "end")
        if not rows:
            self.activity_text.insert("end", "No events recorded yet.")
        else:
            for stamp, category, severity, message in rows:
                self.activity_text.insert("end", f"[{stamp}]  {severity}  {category}\n{message}\n\n")
        self.activity_text.configure(state="disabled")

    def save_threshold(self):
        try:
            value = int(self.threshold_var.get())
            self.settings = self.on_save_threshold(value)
            messagebox.showinfo("SENTINEL settings", f"Alert threshold saved at {value}%.")
        except Exception as exc:
            messagebox.showerror("Settings error", str(exc))

    def generate_report(self):
        destination = filedialog.asksaveasfilename(
            title="Save SENTINEL report",
            defaultextension=".txt",
            initialfile="SENTINEL_Security_Report.txt",
            filetypes=[("Text report", "*.txt")]
        )
        if not destination:
            return
        try:
            data = self.get_report_data()
            lines = [
                "PROJECT SENTINEL — LOCAL SECURITY & SYSTEM REPORT",
                "=" * 58,
                f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                f"Computer: {data['hostname']}",
                "",
                "SYSTEM HEALTH",
                "-" * 58,
                f"CPU usage: {data['health']['cpu']:.1f}%",
                f"Memory usage: {data['health']['memory']:.1f}%",
                f"System disk usage: {data['health']['disk']:.1f}%",
                "",
                "NETWORK SESSION",
                "-" * 58,
                f"Received during this SENTINEL session: {data['received']}",
                f"Sent during this SENTINEL session: {data['sent']}",
                f"Current download rate: {data['download']}",
                f"Current upload rate: {data['upload']}",
                "",
                "CONFIGURATION",
                "-" * 58,
                f"Resource notice threshold: {data['threshold']}%",
                "",
                "RECENT EVENT HISTORY",
                "-" * 58,
            ]
            if data["events"]:
                for stamp, category, severity, message in data["events"]:
                    lines.append(f"{stamp} | {severity} | {category} | {message}")
            else:
                lines.append("No events recorded.")
            lines += ["", "INTERPRETATION", "-" * 58,
                      "This report contains local system observations only.",
                      "High resource use or a connection change is not proof of malicious activity.",
                      "SENTINEL is an educational monitoring tool, not antivirus software."]
            with open(destination, "w", encoding="utf-8") as handle:
                handle.write("\n".join(lines))
            archived = archive_report(destination)
            messagebox.showinfo("Report generated", f"Report saved successfully:\n{destination}\n\nArchive copy:\n{archived}")
        except (OSError, KeyError, TypeError, ValueError) as exc:
            messagebox.showerror("Report failed", str(exc))
