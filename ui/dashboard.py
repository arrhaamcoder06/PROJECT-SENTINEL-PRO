"""Overview tab with live traffic graph and session analytics."""
import tkinter as tk
import customtkinter as ctk
from . import theme

class DashboardTab(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self.cards = {}
        self._build()

    def _build(self):
        heading = ctk.CTkLabel(self, text="NETWORK OVERVIEW", font=ctk.CTkFont(size=21, weight="bold"), text_color=theme.TEXT)
        heading.pack(anchor="w", padx=18, pady=(18, 4))
        ctk.CTkLabel(self, text="Live statistics from this computer", text_color=theme.MUTED).pack(anchor="w", padx=18, pady=(0, 14))

        card_row = ctk.CTkFrame(self, fg_color="transparent")
        card_row.pack(fill="x", padx=12)
        card_specs = [
            ("download", "DOWNLOAD SPEED", "0 B/s", theme.GREEN),
            ("upload", "UPLOAD SPEED", "0 B/s", theme.CYAN),
            ("received", "SESSION RECEIVED", "0 B", theme.TEXT),
            ("sent", "SESSION SENT", "0 B", theme.TEXT)
        ]
        for key, label, initial, color in card_specs:
            card = ctk.CTkFrame(card_row, fg_color=theme.PANEL, corner_radius=14, border_width=1, border_color=theme.BORDER)
            card.pack(side="left", fill="both", expand=True, padx=6, pady=5)
            ctk.CTkLabel(card, text=label, text_color=theme.MUTED, font=ctk.CTkFont(size=10, weight="bold")).pack(anchor="w", padx=14, pady=(13, 4))
            value = ctk.CTkLabel(card, text=initial, text_color=color, font=ctk.CTkFont(size=21, weight="bold"))
            value.pack(anchor="w", padx=14, pady=(0, 14))
            self.cards[key] = value

        graph_panel = ctk.CTkFrame(self, fg_color=theme.PANEL, corner_radius=14, border_width=1, border_color=theme.BORDER)
        graph_panel.pack(fill="both", expand=True, padx=18, pady=(14, 10))
        graph_header = ctk.CTkFrame(graph_panel, fg_color="transparent")
        graph_header.pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkLabel(graph_header, text="LIVE TRAFFIC", font=ctk.CTkFont(size=13, weight="bold"), text_color=theme.TEXT).pack(side="left")
        ctk.CTkLabel(graph_header, text="Green: download   •   Blue: upload", text_color=theme.MUTED, font=ctk.CTkFont(size=10)).pack(side="right")
        self.canvas = tk.Canvas(graph_panel, height=260, bg=theme.PANEL, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.canvas.bind("<Configure>", lambda _event: self.draw_graph())

        self.summary = ctk.CTkLabel(self, text="Average speed: Download 0 B/s  |  Upload 0 B/s", text_color=theme.MUTED)
        self.summary.pack(anchor="w", padx=20, pady=(0, 12))
        self.history = ([], [])

    def update_data(self, snapshot, history, averages):
        self.cards["download"].configure(text=self._rate(snapshot["download_rate"]))
        self.cards["upload"].configure(text=self._rate(snapshot["upload_rate"]))
        self.cards["received"].configure(text=self._bytes(snapshot["session_received"]))
        self.cards["sent"].configure(text=self._bytes(snapshot["session_sent"]))
        self.history = history
        self.summary.configure(text=f"Average speed: Download {self._rate(averages[0])}  |  Upload {self._rate(averages[1])}")
        self.draw_graph()

    def draw_graph(self):
        canvas = self.canvas
        canvas.delete("all")
        width = max(canvas.winfo_width(), 300)
        height = max(canvas.winfo_height(), 180)
        left, right, top, bottom = 48, width - 16, 18, height - 28
        for fraction in (0, .25, .5, .75, 1):
            y = bottom - fraction * (bottom - top)
            canvas.create_line(left, y, right, y, fill=theme.BORDER, dash=(2, 4))
        down, up = self.history
        maximum = max(down + up + [1.0])
        canvas.create_text(8, top, text=self._rate(maximum), anchor="w", fill=theme.MUTED, font=("Segoe UI", 8))
        self._draw_line(down, maximum, left, right, top, bottom, theme.GREEN)
        self._draw_line(up, maximum, left, right, top, bottom, theme.CYAN)
        if not down:
            canvas.create_text((left + right) / 2, (top + bottom) / 2, text="Collecting traffic samples…", fill=theme.MUTED)

    def _draw_line(self, values, maximum, left, right, top, bottom, color):
        if len(values) < 2:
            return
        points = []
        span = right - left
        for index, value in enumerate(values):
            x = left + (index / max(len(values) - 1, 1)) * span
            y = bottom - (value / maximum) * (bottom - top)
            points.extend((x, y))
        self.canvas.create_line(*points, fill=color, width=2, smooth=True)

    @staticmethod
    def _bytes(value):
        units = ["B", "KB", "MB", "GB", "TB"]
        number = float(value)
        for unit in units:
            if number < 1024 or unit == "TB":
                return f"{number:.1f} {unit}"
            number /= 1024

    @classmethod
    def _rate(cls, value):
        return cls._bytes(value) + "/s"
