"""Shared SENTINEL visual theme."""
BG = "#0B1220"
PANEL = "#111C2E"
PANEL_ALT = "#16243A"
BORDER = "#26364F"
TEXT = "#E7EEF8"
MUTED = "#91A3B9"
GREEN = "#25D695"
CYAN = "#42C8F5"
ORANGE = "#F4B860"
RED = "#F07878"

def configure():
    import customtkinter as ctk
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")
