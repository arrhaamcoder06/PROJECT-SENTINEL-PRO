"""
PROJECT SENTINEL PRO - Final Release (Phase 8)
Premium desktop experience for local network intelligence.
Run: python main.py
"""
import customtkinter as ctk
from ui.app import SentinelApp


def main():
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")
    app = SentinelApp()
    app.mainloop()


if __name__ == "__main__":
    main()
