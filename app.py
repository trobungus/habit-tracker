#!/usr/bin/env python3
"""Habit Tracker — sleek desktop GUI, Catppuccin Mocha theme."""

import json
import random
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

# ── Catppuccin Mocha palette ─────────────────────────────────────────────────
BASE   = "#1e1e2e"
MANTLE = "#181825"
CRUST  = "#11111b"
S0     = "#313244"
S1     = "#45475a"
OVR    = "#6c7086"
TXT    = "#cdd6f4"
SUB    = "#a6adc8"
GRN    = "#a6e3a1"
RED    = "#f38ba8"
BLUE   = "#89b4fa"
LAV    = "#b4befe"
MAUVE  = "#cba6f7"
PEACH  = "#fab387"


# ── Data helpers ─────────────────────────────────────────────────────────────

def load_data() -> dict:
    if DATA_FILE.exists():
        return json.loads(DATA_FILE.read_text())
    return {"habits": {}}


def save_data(data: dict) -> None:
    DATA_FILE.write_text(json.dumps(data, indent=2))


def good_streak(completions: list) -> int:
    comp = set(completions)
    check, s = date.today(), 0
    while check.isoformat() in comp:
        s += 1
        check -= timedelta(days=1)
    return s


def bad_streak(slips: list, created: str) -> int:
    if not slips:
        return (date.today() - date.fromisoformat(created)).days + 1
    last = max(date.fromisoformat(d) for d in slips)
    return 0 if last >= date.today() else (date.today() - last).days


def good_longest(completions: list) -> int:
    if not completions:
        return 0
    ds = sorted(date.fromisoformat(d) for d in completions)
    best = cur = 1
    for i in range(1, len(ds)):
        cur = cur + 1 if ds[i] - ds[i-1] == timedelta(days=1) else 1
        best = max(best, cur)
    return best


def bad_longest(slips: list, created: str) -> int:
    if not slips:
        return bad_streak([], created)
    ss = sorted(date.fromisoformat(d) for d in slips)
    gaps = [(ss[0] - date.fromisoformat(created)).days]
    for i in range(1, len(ss)):
        gaps.append((ss[i] - ss[i-1]).days - 1)
    gaps.append((date.today() - ss[-1]).days)
    return max(gaps)


def fmt_streak(n: int) -> str:
    if n >= 100: return f"👑 {n}d"
    if n >= 30:  return f"💎 {n}d"
    if n >= 7:   return f"🔥 {n}d"
    if n >= 2:   return f"⚡ {n}d"
    if n == 1:   return "⚡ 1d"
    return "–"


def completion_rate(events: list, created: str, h_type: str) -> str:
    total = (date.today() - date.fromisoformat(created)).days + 1
    if total == 0:
        return "0%"
    n = len(set(events))
    rate = ((total - n) / total * 100) if h_type == "bad" else (n / total * 100)
    return f"{rate:.0f}%"


def daily_progress(data: dict):
    good = [h for h in data["habits"].values() if h.get("type", "good") == "good"]
    if not good:
        return 0, 0, 0
    done = sum(1 for h in good if TODAY in h.get("completions", []))
    total = len(good)
    return done, total, int(done / total * 100) if total else 0


def get_motd(pct: int) -> str:
    pools = [
        (100, ["Perfect day! 🏆", "You crushed it! 🎉", "100% — absolute legend 👑"]),
        (75,  ["Almost there! 🏃", "So close — push through!", "Final stretch 💪"]),
        (50,  ["Halfway there! 🔥", "You're on a roll ⚡", "Keep that momentum!"]),
        (25,  ["Getting warmed up 🌱", "Good start — keep going!", "Building momentum!"]),
        (0,   ["Let's get started! 💪", "A new day, new chances ✨", "Make today count 🎯"]),
    ]
    for threshold, pool in pools:
        if pct >= threshold:
            return random.choice(pool)
    return "Let's go! 💪"


# ── Dialogs ───────────────────────────────────────────────────────────────────

class AddHabitDialog(ctk.CTkToplevel):
    def __init__(self, parent, on_save):
        super().__init__(parent)
        self.on_save = on_save
        self.title("New Habit")
        self.geometry("440x330")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.lift()
        self.configure(fg_color=MANTLE)

        ctk.CTkLabel(
            self, text="Add a Habit",
            font=ctk.CTkFont(size=20, weight="bold"), text_color=TXT,
        ).pack(pady=(24, 4))

        ctk.CTkLabel(self, text="Name", text_color=SUB, anchor="w").pack(fill="x", padx=32, pady=(10, 0))
        self.name_entry = ctk.CTkEntry(
            self, placeholder_text="e.g. Exercise, No social media…",
            height=36, fg_color=S0, border_color=S1, text_color=TXT,
        )
        self.name_entry.pack(fill="x", padx=32, pady=(4, 14))
        self.name_entry.focus()

        ctk.CTkLabel(self, text="Type", text_color=SUB, anchor="w").pack(fill="x", padx=32)
        self.type_var = ctk.StringVar(value="good")
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=32, pady=(4, 14))
        ctk.CTkRadioButton(
            row, text="🟢  Good habit  (build)",
            variable=self.type_var, value="good",
            text_color=TXT, fg_color=GRN,
        ).pack(side="left", padx=(0, 24))
        ctk.CTkRadioButton(
            row, text="🔴  Bad habit  (break)",
            variable=self.type_var, value="bad",
            text_color=TXT, fg_color=RED,
        ).pack(side="left")

        ctk.CTkLabel(self, text="Daily reminder  (optional)", text_color=SUB, anchor="w").pack(fill="x", padx=32)
        self.reminder_entry = ctk.CTkEntry(
            self, placeholder_text="HH:MM  e.g.  08:00",
            height=36, fg_color=S0, border_color=S1, text_color=TXT,
        )
        self.reminder_entry.pack(fill="x", padx=32, pady=(4, 20))

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=32)
        ctk.CTkButton(
            btns, text="Cancel", fg_color=S0, hover_color=S1,
            text_color=SUB, width=120, command=self.destroy,
        ).pack(side="left", expand=True, padx=(0, 6))
        ctk.CTkButton(
            btns, text="Add Habit", fg_color=BLUE, hover_color=LAV,
            text_color=CRUST, width=120, font=ctk.CTkFont(weight="bold"),
            command=self._save,
        ).pack(side="left", expand=True, padx=(6, 0))
        self.bind("<Return>", lambda _: self._save())

    def _save(self):
        name = self.name_entry.get().strip()
        if not name:
            self.name_entry.configure(border_color=RED)
            return
        self.on_save(name, self.type_var.get(), self.reminder_entry.get().strip())
        self.destroy()


class EditHabitDialog(ctk.CTkToplevel):
    def __init__(self, parent, name: str, on_save):
        super().__init__(parent)
        self.on_save = on_save
        self.title("Rename Habit")
        self.geometry("380x180")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.lift()
        self.configure(fg_color=MANTLE)

        ctk.CTkLabel(
            self, text="Rename Habit",
            font=ctk.CTkFont(size=17, weight="bold"), text_color=TXT,
        ).pack(pady=(22, 8))

        self.entry = ctk.CTkEntry(
            self, height=36, fg_color=S0, border_color=S1, text_color=TXT,
        )
        self.entry.insert(0, name)
        self.entry.pack(fill="x", padx=32, pady=(0, 16))
        self.entry.focus()
        self.entry.select_range(0, "end")

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=32)
        ctk.CTkButton(
            btns, text="Cancel", fg_color=S0, hover_color=S1,
            text_color=SUB, width=110, command=self.destroy,
        ).pack(side="left", expand=True, padx=(0, 6))
        ctk.CTkButton(
            btns, text="Save", fg_color=BLUE, hover_color=LAV,
            text_color=CRUST, width=110, font=ctk.CTkFont(weight="bold"),
            command=self._save,
        ).pack(side="left", expand=True, padx=(6, 0))
        self.bind("<Return>", lambda _: self._save())

    def _save(self):
        new = self.entry.get().strip()
        if new:
            self.on_save(new)
        self.destroy()


# ── Habit Card ────────────────────────────────────────────────────────────────

class HabitCard(ctk.CTkFrame):
    def __init__(self, parent, name, habit, on_action, on_delete, on_edit, **kw):
        super().__init__(parent, corner_radius=14, fg_color=S0, **kw)
        self.name = name
        self.habit = habit
        self.on_action = on_action
        self.on_delete = on_delete
        self.on_edit = on_edit
        self._build()

    def _build(self):
        h_type = self.habit.get("type", "good")
        today  = date.today()

        if h_type == "good":
            events    = self.habit.get("completions", [])
            ev_set    = set(events)
            done      = TODAY in ev_set
            streak    = good_streak(events)
            type_icon = "🟢"
            act_lbl   = "✓  Done" if not done else "↩  Undo"
            act_fg    = BLUE if not done else S1
            act_hov   = LAV  if not done else OVR
            act_cmd   = "done" if not done else "undo"
            stat_txt  = "Done today ✓" if done else "Not done yet"
            stat_col  = GRN if done else OVR
            dots      = [GRN if (today - timedelta(days=i)).isoformat() in ev_set else S1
                         for i in range(6, -1, -1)]
        else:
            events    = self.habit.get("slips", [])
            ev_set    = set(events)
            slipped   = TODAY in ev_set
            streak    = bad_streak(events, self.habit["created"])
            type_icon = "🔴"
            act_lbl   = "↩  Undo" if slipped else "Log Slip"
            act_fg    = OVR  if slipped else S1
            act_hov   = S1
            act_cmd   = "unslip" if slipped else "slip"
            stat_txt  = "Slip recorded" if slipped else "Clean today ✓"
            stat_col  = RED if slipped else GRN
            dots      = [RED if (today - timedelta(days=i)).isoformat() in ev_set else GRN
                         for i in range(6, -1, -1)]

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="x", padx=16, pady=14)
        body.columnconfigure(1, weight=1)

        # Left — name / status / streak
        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nw")

        ctk.CTkLabel(
            left, text=f"{type_icon}  {self.name}",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=TXT, anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            left, text=stat_txt,
            font=ctk.CTkFont(size=11), text_color=stat_col, anchor="w",
        ).pack(anchor="w", pady=(1, 0))
        ctk.CTkLabel(
            left, text=fmt_streak(streak),
            font=ctk.CTkFont(size=11), text_color=SUB, anchor="w",
        ).pack(anchor="w")

        # Centre — 7-day dot row
        mid = ctk.CTkFrame(body, fg_color="transparent")
        mid.grid(row=0, column=1, padx=12)
        ctk.CTkLabel(mid, text="7 days", font=ctk.CTkFont(size=10), text_color=OVR).pack()
        dot_row = ctk.CTkFrame(mid, fg_color="transparent")
        dot_row.pack(pady=(4, 0))
        for col in dots:
            ctk.CTkFrame(dot_row, width=14, height=14, corner_radius=7, fg_color=col).pack(side="left", padx=2)

        # Right — action + edit/delete
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=2, sticky="e")

        ctk.CTkButton(
            right, text=act_lbl, width=100, height=32,
            fg_color=act_fg, hover_color=act_hov,
            text_color=TXT, font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda: self.on_action(self.name, act_cmd),
        ).pack(pady=(0, 4))

        btn_row = ctk.CTkFrame(right, fg_color="transparent")
        btn_row.pack()
        ctk.CTkButton(
            btn_row, text="✎", width=44, height=24,
            fg_color="transparent", hover_color=S1,
            text_color=SUB, font=ctk.CTkFont(size=14),
            command=lambda: self.on_edit(self.name),
        ).pack(side="left", padx=(0, 2))
        ctk.CTkButton(
            btn_row, text="✕", width=44, height=24,
            fg_color="transparent", hover_color="#3a1a1a",
            text_color="#aa6666", font=ctk.CTkFont(size=12),
            command=lambda: self.on_delete(self.name),
        ).pack(side="left")


# ── Today Tab ─────────────────────────────────────────────────────────────────

class TodayTab(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color="transparent")
        self.app = app
        self._summary = ctk.CTkFrame(self, fg_color=S0, corner_radius=14)
        self._summary.pack(fill="x", padx=16, pady=(14, 8))
        self._scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0)
        self._scroll.pack(fill="both", expand=True)
        self._empty = ctk.CTkLabel(
            self._scroll,
            text="No habits yet.\nClick  ＋ Add  to get started.",
            font=ctk.CTkFont(size=14), text_color=OVR,
        )
        self.refresh()

    def _draw_summary(self):
        for w in self._summary.winfo_children():
            w.destroy()
        done, total, pct = daily_progress(self.app.data)

        top = ctk.CTkFrame(self._summary, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(12, 4))
        ctk.CTkLabel(
            top,
            text=f"{done} / {total} habits done today" if total else "No good habits added yet",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=TXT,
        ).pack(side="left")
        ctk.CTkLabel(
            top, text=f"{pct}%",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=GRN if pct == 100 else BLUE,
        ).pack(side="right")

        bar = ctk.CTkProgressBar(
            self._summary, height=8, corner_radius=4,
            fg_color=S1, progress_color=GRN if pct == 100 else BLUE,
        )
        bar.set(pct / 100)
        bar.pack(fill="x", padx=18, pady=(0, 6))

        ctk.CTkLabel(
            self._summary, text=get_motd(pct),
            font=ctk.CTkFont(size=12), text_color=SUB,
        ).pack(anchor="w", padx=18, pady=(0, 12))

    def refresh(self):
        self._draw_summary()
        for w in self._scroll.winfo_children():
            if isinstance(w, HabitCard):
                w.destroy()
        habits = self.app.data["habits"]
        if not habits:
            self._empty.pack(pady=60)
        else:
            self._empty.pack_forget()
            for name, habit in habits.items():
                HabitCard(
                    self._scroll, name=name, habit=habit,
                    on_action=self.app.handle_action,
                    on_delete=self.app.confirm_delete,
                    on_edit=self.app.edit_habit,
                ).pack(fill="x", padx=16, pady=(8, 0))


# ── Weekly Tab ────────────────────────────────────────────────────────────────

class WeeklyTab(ctk.CTkScrollableFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.app = app
        self.refresh()

    def refresh(self):
        for w in self.winfo_children():
            w.destroy()

        today = date.today()
        days  = [today - timedelta(days=6-i) for i in range(7)]

        # Header
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=16, pady=(14, 6))
        ctk.CTkLabel(hdr, text="Habit", width=170, anchor="w",
                     text_color=SUB, font=ctk.CTkFont(size=12)).grid(row=0, column=0, padx=(0, 6))
        for i, d in enumerate(days):
            is_today = d == today
            ctk.CTkLabel(
                hdr,
                text=f"{d.strftime('%a')}\n{d.strftime('%-d')}",
                width=44, justify="center",
                text_color=TXT if is_today else SUB,
                font=ctk.CTkFont(size=11, weight="bold" if is_today else "normal"),
            ).grid(row=0, column=i+1, padx=2)

        habits = self.app.data["habits"]
        if not habits:
            ctk.CTkLabel(self, text="No habits yet.", text_color=OVR).pack(pady=40)
            return

        for name, habit in habits.items():
            h_type = habit.get("type", "good")
            row_f  = ctk.CTkFrame(self, fg_color=S0, corner_radius=10)
            row_f.pack(fill="x", padx=16, pady=(0, 6))
            inner  = ctk.CTkFrame(row_f, fg_color="transparent")
            inner.pack(fill="x", padx=12, pady=10)

            icon = "🟢" if h_type == "good" else "🔴"
            ctk.CTkLabel(
                inner, text=f"{icon}  {name}", width=170, anchor="w",
                text_color=TXT, font=ctk.CTkFont(size=12, weight="bold"),
            ).grid(row=0, column=0, padx=(0, 6))

            ev_set = set(habit.get("completions" if h_type == "good" else "slips", []))
            for i, d in enumerate(days):
                hit = d.isoformat() in ev_set
                color = (GRN if hit else S1) if h_type == "good" else (RED if hit else GRN)
                ctk.CTkFrame(inner, width=22, height=22, corner_radius=11, fg_color=color).grid(
                    row=0, column=i+1, padx=9
                )


# ── Stats Tab ─────────────────────────────────────────────────────────────────

class StatsTab(ctk.CTkScrollableFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.app = app
        self.refresh()

    def refresh(self):
        for w in self.winfo_children():
            w.destroy()

        data   = self.app.data
        habits = data["habits"]
        if not habits:
            ctk.CTkLabel(self, text="No habits yet.", text_color=OVR).pack(pady=40)
            return

        done, total, pct = daily_progress(data)
        good_habits = [h for h in habits.values() if h.get("type", "good") == "good"]
        bad_habits  = [h for h in habits.values() if h.get("type", "good") == "bad"]

        # ── Overview cards
        ctk.CTkLabel(self, text="Overview",
                     font=ctk.CTkFont(size=16, weight="bold"), text_color=TXT,
                     ).pack(anchor="w", padx=16, pady=(16, 8))

        ov_row = ctk.CTkFrame(self, fg_color="transparent")
        ov_row.pack(fill="x", padx=16, pady=(0, 16))

        def stat_card(label, value, color=TXT):
            f = ctk.CTkFrame(ov_row, fg_color=S0, corner_radius=12)
            f.pack(side="left", expand=True, fill="x", padx=(0, 8))
            ctk.CTkLabel(f, text=value, font=ctk.CTkFont(size=22, weight="bold"), text_color=color).pack(pady=(12, 2))
            ctk.CTkLabel(f, text=label, font=ctk.CTkFont(size=11), text_color=SUB).pack(pady=(0, 12))

        stat_card("Total habits",  str(len(habits)))
        stat_card("Done today",    f"{done}/{total}", GRN if pct == 100 else BLUE)
        stat_card("Building",      str(len(good_habits)), GRN)
        stat_card("Breaking",      str(len(bad_habits)),  RED)

        # ── Per-habit breakdown
        ctk.CTkLabel(self, text="Habit Breakdown",
                     font=ctk.CTkFont(size=16, weight="bold"), text_color=TXT,
                     ).pack(anchor="w", padx=16, pady=(0, 8))

        for name, habit in habits.items():
            h_type = habit.get("type", "good")
            icon   = "🟢" if h_type == "good" else "🔴"

            if h_type == "good":
                events = habit.get("completions", [])
                streak = good_streak(events)
                best   = good_longest(events)
                rate   = completion_rate(events, habit["created"], h_type)
                ev_lbl = f"{len(set(events))} days done"
            else:
                events = habit.get("slips", [])
                streak = bad_streak(events, habit["created"])
                best   = bad_longest(events, habit["created"])
                rate   = completion_rate(events, habit["created"], h_type)
                ev_lbl = f"{len(set(events))} slips"

            card = ctk.CTkFrame(self, fg_color=S0, corner_radius=12)
            card.pack(fill="x", padx=16, pady=(0, 8))

            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x", padx=14, pady=(12, 6))
            ctk.CTkLabel(
                top, text=f"{icon}  {name}",
                font=ctk.CTkFont(size=13, weight="bold"), text_color=TXT,
            ).pack(side="left")
            ctk.CTkLabel(
                top, text=fmt_streak(streak),
                font=ctk.CTkFont(size=12), text_color=MAUVE,
            ).pack(side="right")

            mini_row = ctk.CTkFrame(card, fg_color="transparent")
            mini_row.pack(fill="x", padx=14, pady=(0, 12))

            def mini(label, value, parent=mini_row):
                f = ctk.CTkFrame(parent, fg_color=S1, corner_radius=8)
                f.pack(side="left", padx=(0, 6))
                ctk.CTkLabel(f, text=value, font=ctk.CTkFont(size=13, weight="bold"), text_color=TXT).pack(padx=12, pady=(6, 1))
                ctk.CTkLabel(f, text=label, font=ctk.CTkFont(size=10), text_color=OVR).pack(padx=12, pady=(0, 6))

            mini("Current streak",   fmt_streak(streak))
            mini("Best streak",      f"{best}d")
            mini("Total",            ev_lbl)
            mini("Rate",             rate)


# ── Main Window ───────────────────────────────────────────────────────────────

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Habit Tracker")
        self.geometry("800x660")
        self.minsize(660, 520)
        self.configure(fg_color=BASE)
        self.data = load_data()
        self._build()

    def _build(self):
        # Header
        hdr = ctk.CTkFrame(self, corner_radius=0, fg_color=CRUST, height=56)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        ctk.CTkLabel(
            hdr, text="Habit Tracker",
            font=ctk.CTkFont(size=20, weight="bold"), text_color=TXT,
        ).pack(side="left", padx=20)

        ctk.CTkButton(
            hdr, text="＋  Add",
            width=90, height=32,
            fg_color=BLUE, hover_color=LAV, text_color=CRUST,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._open_add,
        ).pack(side="right", padx=16, pady=12)

        ctk.CTkLabel(
            hdr, text=date.today().strftime("%A, %B %-d"),
            font=ctk.CTkFont(size=12), text_color=OVR,
        ).pack(side="right", padx=(0, 4))

        # Tabs
        self.tabs = ctk.CTkTabview(
            self, fg_color=BASE,
            segmented_button_fg_color=MANTLE,
            segmented_button_selected_color=BLUE,
            segmented_button_selected_hover_color=LAV,
            segmented_button_unselected_color=MANTLE,
            segmented_button_unselected_hover_color=S0,
            text_color=TXT,
        )
        self.tabs.pack(fill="both", expand=True)

        for tab in ("Today", "Weekly", "Stats"):
            self.tabs.add(tab)

        self.today_tab  = TodayTab(self.tabs.tab("Today"), self)
        self.today_tab.pack(fill="both", expand=True)

        self.weekly_tab = WeeklyTab(self.tabs.tab("Weekly"), self)
        self.weekly_tab.pack(fill="both", expand=True)

        self.stats_tab  = StatsTab(self.tabs.tab("Stats"), self)
        self.stats_tab.pack(fill="both", expand=True)

    def _refresh_all(self):
        self.data = load_data()
        self.today_tab.refresh()
        self.weekly_tab.refresh()
        self.stats_tab.refresh()

    def handle_action(self, name: str, cmd: str):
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
        self._refresh_all()

    def edit_habit(self, name: str):
        def do_rename(new_name: str):
            if new_name == name or new_name in self.data["habits"]:
                return
            self.data["habits"][new_name] = self.data["habits"].pop(name)
            save_data(self.data)
            self._refresh_all()
        EditHabitDialog(self, name, do_rename)

    def confirm_delete(self, name: str):
        dlg = ctk.CTkToplevel(self)
        dlg.title("Remove habit")
        dlg.geometry("320x160")
        dlg.resizable(False, False)
        dlg.transient(self)
        dlg.grab_set()
        dlg.lift()
        dlg.configure(fg_color=MANTLE)

        ctk.CTkLabel(
            dlg, text=f'Remove "{name}"?',
            font=ctk.CTkFont(size=14, weight="bold"), text_color=TXT,
        ).pack(pady=(28, 4))
        ctk.CTkLabel(dlg, text="All history will be lost.", text_color=OVR).pack(pady=(0, 18))

        row = ctk.CTkFrame(dlg, fg_color="transparent")
        row.pack()
        ctk.CTkButton(
            row, text="Cancel", width=110, fg_color=S0, hover_color=S1,
            text_color=SUB, command=dlg.destroy,
        ).pack(side="left", padx=6)

        def _del():
            del self.data["habits"][name]
            save_data(self.data)
            dlg.destroy()
            self._refresh_all()

        ctk.CTkButton(
            row, text="Remove", width=110, fg_color="#7a2020", hover_color="#9a2020",
            command=_del,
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
        self._refresh_all()


if __name__ == "__main__":
    App().mainloop()
