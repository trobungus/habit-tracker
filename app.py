#!/usr/bin/env python3
"""Habit Tracker — desktop GUI built with CustomTkinter."""

import json
import sys
from datetime import date, timedelta
from pathlib import Path

try:
    import customtkinter as ctk
except ImportError:
    print("Run: python3 -m pip install customtkinter")
    sys.exit(1)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

DATA_FILE = Path(__file__).parent / "habits.json"
TODAY = date.today().isoformat()


# ---------------------------------------------------------------------------
# Data helpers
# ---------------------------------------------------------------------------

def load_data() -> dict:
    if DATA_FILE.exists():
        return json.loads(DATA_FILE.read_text())
    return {"habits": {}}


def save_data(data: dict) -> None:
    DATA_FILE.write_text(json.dumps(data, indent=2))


def good_streak(completions: list) -> int:
    comp_set = set(completions)
    check = date.today()
    streak = 0
    while check.isoformat() in comp_set:
        streak += 1
        check -= timedelta(days=1)
    return streak


def bad_streak(slips: list, created: str) -> int:
    if not slips:
        return (date.today() - date.fromisoformat(created)).days + 1
    last_slip = max(date.fromisoformat(d) for d in slips)
    if last_slip >= date.today():
        return 0
    return (date.today() - last_slip).days


def fmt_streak(streak: int) -> str:
    if streak >= 100:
        return f"👑  {streak} day streak"
    elif streak >= 30:
        return f"💎  {streak} day streak"
    elif streak >= 7:
        return f"🔥  {streak} day streak"
    elif streak > 1:
        return f"⚡  {streak} day streak"
    elif streak == 1:
        return "⚡  1 day streak"
    return "No streak yet"


# ---------------------------------------------------------------------------
# Add Habit dialog
# ---------------------------------------------------------------------------

class AddHabitDialog(ctk.CTkToplevel):
    def __init__(self, parent, on_save):
        super().__init__(parent)
        self.on_save = on_save
        self.title("Add Habit")
        self.geometry("420x320")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.lift()

        ctk.CTkLabel(
            self, text="New Habit",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(pady=(24, 4))

        ctk.CTkLabel(self, text="Name", anchor="w").pack(fill="x", padx=32, pady=(8, 0))
        self.name_entry = ctk.CTkEntry(
            self, placeholder_text="e.g. Exercise, Read 30 mins, No junk food…",
            height=36,
        )
        self.name_entry.pack(fill="x", padx=32, pady=(2, 12))
        self.name_entry.focus()

        ctk.CTkLabel(self, text="Type", anchor="w").pack(fill="x", padx=32)
        self.type_var = ctk.StringVar(value="good")
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=32, pady=(4, 14))
        ctk.CTkRadioButton(
            row, text="🟢  Good habit  (build)", variable=self.type_var, value="good",
        ).pack(side="left", padx=(0, 24))
        ctk.CTkRadioButton(
            row, text="🔴  Bad habit  (break)", variable=self.type_var, value="bad",
        ).pack(side="left")

        ctk.CTkLabel(self, text="Daily reminder  (optional)", anchor="w").pack(fill="x", padx=32)
        self.reminder_entry = ctk.CTkEntry(
            self, placeholder_text="HH:MM — e.g. 08:00", height=36,
        )
        self.reminder_entry.pack(fill="x", padx=32, pady=(2, 20))

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=32)
        ctk.CTkButton(
            btns, text="Cancel", width=120, fg_color="#3a3a3a",
            hover_color="#4a4a4a", command=self.destroy,
        ).pack(side="left", expand=True, padx=(0, 6))
        ctk.CTkButton(
            btns, text="Add Habit", width=120, command=self.save,
        ).pack(side="left", expand=True, padx=(6, 0))

        self.bind("<Return>", lambda _: self.save())

    def save(self):
        name = self.name_entry.get().strip()
        if not name:
            self.name_entry.configure(border_color="red")
            return
        self.on_save(name, self.type_var.get(), self.reminder_entry.get().strip())
        self.destroy()


# ---------------------------------------------------------------------------
# Habit card
# ---------------------------------------------------------------------------

class HabitCard(ctk.CTkFrame):
    def __init__(self, parent, name: str, habit: dict, on_action, on_delete, **kw):
        super().__init__(parent, corner_radius=14, fg_color="#252535", **kw)
        self.name = name
        self.habit = habit
        self.on_action = on_action
        self.on_delete = on_delete
        self._build()

    def _build(self):
        h_type = self.habit.get("type", "good")
        today = date.today()

        if h_type == "good":
            events = self.habit.get("completions", [])
            event_set = set(events)
            done_today = TODAY in event_set
            streak = good_streak(events)
            type_icon = "🟢"
            action_label = "✓  Undo" if done_today else "Mark Done"
            action_color = "#2a6e2a" if done_today else "#1a5fa8"
            action_hover = "#3a8a3a" if done_today else "#1a4a88"
            action_cmd = "undo" if done_today else "done"
            status_text = "Done today ✓" if done_today else "Not done yet"
            status_color = "#4CAF50" if done_today else "#888888"
            dot_colors = [
                "#4CAF50" if (today - timedelta(days=i)).isoformat() in event_set else "#3a3a4a"
                for i in range(6, -1, -1)
            ]
            dot_symbols = ["●"] * 7
        else:
            events = self.habit.get("slips", [])
            event_set = set(events)
            slipped = TODAY in event_set
            streak = bad_streak(events, self.habit["created"])
            type_icon = "🔴"
            action_label = "↩ Undo Slip" if slipped else "Log Slip"
            action_color = "#6e2a2a" if slipped else "#3a3a3a"
            action_hover = "#8a3a3a" if slipped else "#4a4a4a"
            action_cmd = "unslip" if slipped else "slip"
            status_text = "Slip recorded ✗" if slipped else "Clean today ✓"
            status_color = "#e05555" if slipped else "#4CAF50"
            dot_symbols = [
                "✗" if (today - timedelta(days=i)).isoformat() in event_set else "●"
                for i in range(6, -1, -1)
            ]
            dot_colors = [
                "#e05555" if s == "✗" else "#4CAF50" for s in dot_symbols
            ]

        # --- Layout -------------------------------------------------------
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="x", padx=18, pady=14)
        body.columnconfigure(1, weight=1)

        # Left column — name / status / streak
        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            left,
            text=f"{type_icon}  {self.name}",
            font=ctk.CTkFont(size=15, weight="bold"),
            anchor="w",
        ).pack(anchor="w")

        ctk.CTkLabel(
            left, text=status_text,
            font=ctk.CTkFont(size=11),
            text_color=status_color, anchor="w",
        ).pack(anchor="w", pady=(1, 0))

        ctk.CTkLabel(
            left, text=fmt_streak(streak),
            font=ctk.CTkFont(size=11),
            text_color="#777799", anchor="w",
        ).pack(anchor="w")

        # Centre column — 7-day dots
        mid = ctk.CTkFrame(body, fg_color="transparent")
        mid.grid(row=0, column=1, padx=16)

        ctk.CTkLabel(
            mid, text="last 7 days",
            font=ctk.CTkFont(size=10), text_color="#555566",
        ).pack()

        dot_row = ctk.CTkFrame(mid, fg_color="transparent")
        dot_row.pack(pady=(2, 0))
        for sym, col in zip(dot_symbols, dot_colors):
            ctk.CTkLabel(
                dot_row, text=sym,
                font=ctk.CTkFont(size=16),
                text_color=col, width=20,
            ).pack(side="left", padx=1)

        # Right column — action + remove
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=2, sticky="e")

        ctk.CTkButton(
            right, text=action_label,
            width=110, height=34,
            fg_color=action_color, hover_color=action_hover,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda: self.on_action(self.name, action_cmd),
        ).pack(pady=(0, 6))

        ctk.CTkButton(
            right, text="Remove",
            width=110, height=26,
            fg_color="transparent",
            hover_color="#3a1a1a",
            border_width=1, border_color="#554444",
            text_color="#996666",
            font=ctk.CTkFont(size=11),
            command=lambda: self.on_delete(self.name),
        ).pack()


# ---------------------------------------------------------------------------
# Main app window
# ---------------------------------------------------------------------------

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Habit Tracker")
        self.geometry("740x620")
        self.minsize(620, 420)
        self.data = load_data()
        self._build_ui()
        self._refresh()

    def _build_ui(self):
        # ── Header ──────────────────────────────────────────────────────────
        header = ctk.CTkFrame(self, corner_radius=0, fg_color="#16213e", height=60)
        header.pack(fill="x")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header, text="Habit Tracker",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="white",
        ).pack(side="left", padx=22)

        ctk.CTkButton(
            header, text="＋  Add Habit",
            width=120, height=34,
            command=self._open_add,
        ).pack(side="right", padx=18, pady=13)

        ctk.CTkLabel(
            header,
            text=date.today().strftime("%A, %B %-d"),
            font=ctk.CTkFont(size=12),
            text_color="#8888aa",
        ).pack(side="right", padx=(0, 4))

        # ── Scrollable list ──────────────────────────────────────────────────
        self.scroll = ctk.CTkScrollableFrame(
            self, fg_color="#1a1a2a", corner_radius=0,
        )
        self.scroll.pack(fill="both", expand=True)

        self.empty_label = ctk.CTkLabel(
            self.scroll,
            text="No habits yet.\nClick  ＋ Add Habit  to begin.",
            font=ctk.CTkFont(size=14),
            text_color="#444455",
        )

    def _refresh(self):
        for w in self.scroll.winfo_children():
            if isinstance(w, HabitCard):
                w.destroy()

        self.data = load_data()
        habits = self.data["habits"]

        if not habits:
            self.empty_label.pack(pady=100)
        else:
            self.empty_label.pack_forget()
            for name, habit in habits.items():
                HabitCard(
                    self.scroll, name=name, habit=habit,
                    on_action=self._handle_action,
                    on_delete=self._confirm_delete,
                ).pack(fill="x", padx=16, pady=(12, 0))

    def _handle_action(self, name: str, cmd: str):
        habit = self.data["habits"][name]
        if cmd == "done":
            cs = habit.setdefault("completions", [])
            if TODAY not in cs:
                cs.append(TODAY)
        elif cmd == "undo":
            cs = habit.get("completions", [])
            if TODAY in cs:
                cs.remove(TODAY)
        elif cmd == "slip":
            sl = habit.setdefault("slips", [])
            if TODAY not in sl:
                sl.append(TODAY)
        elif cmd == "unslip":
            sl = habit.get("slips", [])
            if TODAY in sl:
                sl.remove(TODAY)
        save_data(self.data)
        self._refresh()

    def _confirm_delete(self, name: str):
        dlg = ctk.CTkToplevel(self)
        dlg.title("Remove habit")
        dlg.geometry("320x160")
        dlg.resizable(False, False)
        dlg.transient(self)
        dlg.grab_set()
        dlg.lift()

        ctk.CTkLabel(
            dlg, text=f'Remove  “{name}”?',
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(pady=(28, 4))
        ctk.CTkLabel(
            dlg, text="All history will be lost.",
            text_color="#888888", font=ctk.CTkFont(size=12),
        ).pack(pady=(0, 18))

        row = ctk.CTkFrame(dlg, fg_color="transparent")
        row.pack()
        ctk.CTkButton(
            row, text="Cancel", width=110,
            fg_color="#3a3a3a", hover_color="#4a4a4a",
            command=dlg.destroy,
        ).pack(side="left", padx=6)

        def _delete():
            del self.data["habits"][name]
            save_data(self.data)
            dlg.destroy()
            self._refresh()

        ctk.CTkButton(
            row, text="Remove", width=110,
            fg_color="#7a2020", hover_color="#9a2020",
            command=_delete,
        ).pack(side="left", padx=6)

    def _open_add(self):
        AddHabitDialog(self, self._save_habit)

    def _save_habit(self, name: str, h_type: str, reminder: str):
        if name in self.data["habits"]:
            return
        entry: dict = {"type": h_type, "created": TODAY}
        entry["completions" if h_type == "good" else "slips"] = []
        if reminder:
            entry["reminder"] = reminder
        self.data["habits"][name] = entry
        save_data(self.data)
        self._refresh()


# ---------------------------------------------------------------------------

if __name__ == "__main__":
    App().mainloop()
