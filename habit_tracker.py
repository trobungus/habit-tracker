#!/usr/bin/env python3
"""Habit Tracker — build good habits, break bad ones."""

import json
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.prompt import Prompt, Confirm
    from rich.text import Text
except ImportError:
    print("Missing dependency. Run: python3 -m pip install rich")
    sys.exit(1)

console = Console()
DATA_FILE = Path(__file__).parent / "habits.json"
TODAY = date.today().isoformat()
NOW = datetime.now()


# ---------------------------------------------------------------------------
# Data I/O
# ---------------------------------------------------------------------------

def load_data() -> dict:
    if DATA_FILE.exists():
        return json.loads(DATA_FILE.read_text())
    return {"habits": {}}


def save_data(data: dict) -> None:
    DATA_FILE.write_text(json.dumps(data, indent=2))


# ---------------------------------------------------------------------------
# Streak calculations
# ---------------------------------------------------------------------------

def good_streak(completions: list) -> int:
    """Consecutive days ending today where habit was completed."""
    if not completions:
        return 0
    comp_set = set(completions)
    check = date.today()
    streak = 0
    while check.isoformat() in comp_set:
        streak += 1
        check -= timedelta(days=1)
    return streak


def bad_streak(slips: list, created: str) -> int:
    """Days clean since last slip (or since creation if never slipped)."""
    if not slips:
        return (date.today() - date.fromisoformat(created)).days + 1
    last_slip = max(date.fromisoformat(d) for d in slips)
    if last_slip >= date.today():
        return 0
    return (date.today() - last_slip).days


def good_longest(completions: list) -> int:
    if not completions:
        return 0
    sorted_dates = sorted(date.fromisoformat(d) for d in completions)
    max_s = current = 1
    for i in range(1, len(sorted_dates)):
        if sorted_dates[i] - sorted_dates[i - 1] == timedelta(days=1):
            current += 1
            max_s = max(max_s, current)
        else:
            current = 1
    return max_s


def bad_longest(slips: list, created: str) -> int:
    """Longest clean run ever recorded."""
    if not slips:
        return bad_streak([], created)
    sorted_slips = sorted(date.fromisoformat(d) for d in slips)
    gaps = []
    gaps.append((sorted_slips[0] - date.fromisoformat(created)).days)
    for i in range(1, len(sorted_slips)):
        gaps.append((sorted_slips[i] - sorted_slips[i - 1]).days - 1)
    gaps.append((date.today() - sorted_slips[-1]).days)
    return max(gaps)


def streak_label(streak: int) -> str:
    if streak >= 100:
        return f"👑 {streak}d"
    elif streak >= 30:
        return f"💎 {streak}d"
    elif streak >= 7:
        return f"🔥 {streak}d"
    else:
        return f"{streak}d"


# ---------------------------------------------------------------------------
# macOS reminders
# ---------------------------------------------------------------------------

def send_notification(title: str, message: str) -> None:
    script = f'display notification "{message}" with title "{title}"'
    try:
        subprocess.run(
            ["osascript", "-e", script],
            check=True, capture_output=True, timeout=3,
        )
    except Exception:
        pass  # Silently skip if not on macOS or permission denied


def check_reminders(data: dict) -> None:
    """Fire macOS notifications for any habits whose reminder time has passed today."""
    for name, habit in data["habits"].items():
        reminder = habit.get("reminder")
        if not reminder:
            continue
        try:
            reminder_dt = datetime.strptime(reminder, "%H:%M").replace(
                year=NOW.year, month=NOW.month, day=NOW.day
            )
        except ValueError:
            continue
        if NOW < reminder_dt:
            continue

        h_type = habit.get("type", "good")
        if h_type == "good":
            if TODAY not in habit.get("completions", []):
                send_notification("Habit Reminder 🟢", f"Time to: {name}")
        else:
            if TODAY not in habit.get("slips", []):
                send_notification("Stay Strong! 🔴", f"Keep avoiding: {name}")


# ---------------------------------------------------------------------------
# Display
# ---------------------------------------------------------------------------

def show_habits(data: dict) -> None:
    habits = data["habits"]
    if not habits:
        console.print("[dim]No habits yet. Type [bold]add <name>[/bold] to get started.[/dim]\n")
        return

    table = Table(
        show_header=True,
        header_style="bold cyan",
        box=None,
        padding=(0, 2),
    )
    table.add_column("", justify="center")       # type icon
    table.add_column("Habit", style="bold")
    table.add_column("Today", justify="center")
    table.add_column("Streak", justify="right")
    table.add_column("Best", justify="right")
    table.add_column("Reminder", justify="center", style="dim")
    table.add_column("Last 14 days")

    today_dt = date.today()

    for name, habit in habits.items():
        h_type = habit.get("type", "good")

        if h_type == "good":
            completions = habit.get("completions", [])
            comp_set = set(completions)
            done_today = TODAY in comp_set
            streak = good_streak(completions)
            best = good_longest(completions)
            today_cell = Text("✓ done", style="bold green") if done_today else Text("–", style="dim")
            type_icon = "🟢"
            mini = [
                "[green]●[/green]" if (today_dt - timedelta(days=i)).isoformat() in comp_set else "[dim]○[/dim]"
                for i in range(13, -1, -1)
            ]
        else:
            slips = habit.get("slips", [])
            slip_set = set(slips)
            slipped_today = TODAY in slip_set
            streak = bad_streak(slips, habit["created"])
            best = bad_longest(slips, habit["created"])
            today_cell = Text("✗ slip", style="bold red") if slipped_today else Text("✓ clean", style="bold green")
            type_icon = "🔴"
            mini = [
                "[red]✗[/red]" if (today_dt - timedelta(days=i)).isoformat() in slip_set else "[green]●[/green]"
                for i in range(13, -1, -1)
            ]

        table.add_row(
            type_icon,
            name,
            today_cell,
            streak_label(streak),
            f"{best}d",
            habit.get("reminder") or "–",
            " ".join(mini),
        )

    console.print(table)
    console.print()


def show_history(data: dict, name: str) -> None:
    if name not in data["habits"]:
        console.print(f"[red]Not found:[/red] {name}")
        return

    habit = data["habits"][name]
    h_type = habit.get("type", "good")
    today_dt = date.today()

    if h_type == "good":
        events = set(habit.get("completions", []))
        streak = good_streak(list(events))
        best = good_longest(list(events))
        console.print(f"\n[bold]🟢 {name}[/bold] — last 60 days\n")
        row: list = []
        for i in range(59, -1, -1):
            d = (today_dt - timedelta(days=i)).isoformat()
            row.append("[green]●[/green]" if d in events else "[dim]○[/dim]")
            if len(row) == 10:
                console.print("  " + "  ".join(row))
                row = []
        if row:
            console.print("  " + "  ".join(row))
        label = "completions"
    else:
        events = set(habit.get("slips", []))
        streak = bad_streak(list(events), habit["created"])
        best = bad_longest(list(events), habit["created"])
        console.print(f"\n[bold]🔴 {name}[/bold] — last 60 days  [dim](● = clean, ✗ = slip)[/dim]\n")
        row = []
        for i in range(59, -1, -1):
            d = (today_dt - timedelta(days=i)).isoformat()
            row.append("[red]✗[/red]" if d in events else "[green]●[/green]")
            if len(row) == 10:
                console.print("  " + "  ".join(row))
                row = []
        if row:
            console.print("  " + "  ".join(row))
        label = "slips"

    console.print(f"\n  Total {label}:       [bold]{len(events)}[/bold]")
    console.print(f"  Current streak:    [bold]{streak_label(streak)}[/bold]")
    console.print(f"  Best streak:       [bold]{best}d[/bold]")
    if habit.get("reminder"):
        console.print(f"  Reminder:          [bold]{habit['reminder']}[/bold]")
    console.print()


def show_help() -> None:
    console.print(
        Panel(
            "  [bold]Good habits[/bold] [dim]🟢 — things to do daily[/dim]\n"
            "  [green]done <name>[/green]              Mark complete for today\n"
            "  [green]undo <name>[/green]              Unmark today's completion\n\n"
            "  [bold]Bad habits[/bold] [dim]🔴 — things to avoid[/dim]\n"
            "  [green]slip <name>[/green]              Record a slip for today\n\n"
            "  [bold]Manage[/bold]\n"
            "  [green]add <name>[/green]               Add a habit (prompts for type)\n"
            "  [green]remove <name>[/green]            Delete a habit\n"
            "  [green]remind <name> <HH:MM>[/green]    Set daily reminder (macOS)\n"
            "  [green]remind <name> off[/green]        Remove reminder\n\n"
            "  [bold]View[/bold]\n"
            "  [green]list[/green]                     Show all habits\n"
            "  [green]history <name>[/green]           60-day grid + stats\n"
            "  [green]help[/green]                     Show this message\n"
            "  [green]quit[/green]                     Exit\n\n"
            "  [bold]Streak milestones[/bold]\n"
            "  [dim]7 days 🔥   30 days 💎   100 days 👑[/dim]",
            title="[bold cyan]Commands[/bold cyan]",
            border_style="dim",
        )
    )


# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------

def add_habit(data: dict, name: str) -> None:
    if name in data["habits"]:
        console.print(f"[yellow]'{name}' already exists.[/yellow]")
        return
    console.print(f"  Adding: [bold]{name}[/bold]")
    h_type = Prompt.ask("  Type", choices=["good", "bad"], default="good")
    reminder = Prompt.ask(
        "  Daily reminder [dim](HH:MM — or press Enter to skip)[/dim]",
        default="",
    ).strip()

    entry: dict = {"type": h_type, "created": TODAY}
    entry["completions" if h_type == "good" else "slips"] = []

    if reminder:
        try:
            datetime.strptime(reminder, "%H:%M")
            entry["reminder"] = reminder
        except ValueError:
            console.print("[yellow]Invalid time — reminder not set. Use HH:MM, e.g. 08:30[/yellow]")

    data["habits"][name] = entry
    save_data(data)
    icon = "🟢" if h_type == "good" else "🔴"
    console.print(f"[green]Added {icon}:[/green] {name}")


def mark_done(data: dict, name: str) -> None:
    if name not in data["habits"]:
        console.print(f"[red]Not found:[/red] {name}")
        return
    habit = data["habits"][name]
    if habit.get("type", "good") == "bad":
        console.print(f"[yellow]'{name}' is a bad habit — use [bold]slip[/bold] to log a slip.[/yellow]")
        return
    completions = habit.setdefault("completions", [])
    if TODAY in completions:
        console.print(f"[yellow]Already done today:[/yellow] {name}")
        return
    completions.append(TODAY)
    save_data(data)
    streak = good_streak(completions)
    extra = f"  {streak_label(streak)}" if streak > 1 else ""
    console.print(f"[green]✓ Done:[/green] {name}{extra}")


def unmark_done(data: dict, name: str) -> None:
    if name not in data["habits"]:
        console.print(f"[red]Not found:[/red] {name}")
        return
    completions = data["habits"][name].get("completions", [])
    if TODAY not in completions:
        console.print(f"[yellow]Not marked done today:[/yellow] {name}")
        return
    completions.remove(TODAY)
    save_data(data)
    console.print(f"[dim]Unmarked for today:[/dim] {name}")


def record_slip(data: dict, name: str) -> None:
    if name not in data["habits"]:
        console.print(f"[red]Not found:[/red] {name}")
        return
    habit = data["habits"][name]
    if habit.get("type", "good") == "good":
        console.print(f"[yellow]'{name}' is a good habit — use [bold]done[/bold] to mark it.[/yellow]")
        return
    slips = habit.setdefault("slips", [])
    if TODAY in slips:
        console.print(f"[yellow]Slip already recorded today:[/yellow] {name}")
        return
    slips.append(TODAY)
    save_data(data)
    console.print(f"[red]Slip recorded:[/red] {name}  [dim]Tomorrow is a fresh start.[/dim]")


def remove_habit(data: dict, name: str) -> None:
    if name not in data["habits"]:
        console.print(f"[red]Not found:[/red] {name}")
        return
    if Confirm.ask(f"[red]Delete '{name}'?[/red]"):
        del data["habits"][name]
        save_data(data)
        console.print(f"[red]Removed:[/red] {name}")


def set_reminder(data: dict, name: str, time_str: str) -> None:
    if name not in data["habits"]:
        console.print(f"[red]Not found:[/red] {name}")
        return
    if time_str.lower() == "off":
        data["habits"][name].pop("reminder", None)
        save_data(data)
        console.print(f"[dim]Reminder removed:[/dim] {name}")
        return
    try:
        datetime.strptime(time_str, "%H:%M")
    except ValueError:
        console.print("[red]Invalid time. Use HH:MM, e.g. 07:30[/red]")
        return
    data["habits"][name]["reminder"] = time_str
    save_data(data)
    console.print(f"[green]Reminder set:[/green] {name} at {time_str}")


# ---------------------------------------------------------------------------
# REPL
# ---------------------------------------------------------------------------

def handle(line: str, data: dict) -> bool:
    parts = line.strip().split(None, 1)
    if not parts:
        return True
    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if cmd in ("quit", "exit", "q"):
        return False
    elif cmd == "list":
        show_habits(data)
    elif cmd == "add":
        add_habit(data, arg) if arg else console.print("[red]Usage: add <name>[/red]")
    elif cmd == "done":
        mark_done(data, arg) if arg else console.print("[red]Usage: done <name>[/red]")
    elif cmd == "undo":
        unmark_done(data, arg) if arg else console.print("[red]Usage: undo <name>[/red]")
    elif cmd == "slip":
        record_slip(data, arg) if arg else console.print("[red]Usage: slip <name>[/red]")
    elif cmd == "remove":
        remove_habit(data, arg) if arg else console.print("[red]Usage: remove <name>[/red]")
    elif cmd == "history":
        show_history(data, arg) if arg else console.print("[red]Usage: history <name>[/red]")
    elif cmd == "remind":
        sub = arg.split(None, 1)
        if len(sub) == 2:
            set_reminder(data, sub[0], sub[1])
        else:
            console.print("[red]Usage: remind <name> <HH:MM>   or   remind <name> off[/red]")
    elif cmd == "help":
        show_help()
    else:
        console.print(f"[red]Unknown command:[/red] {cmd}  (type [bold]help[/bold])")
    return True


def main() -> None:
    console.print(
        Panel(
            "[bold]Build good habits. Break bad ones.[/bold]\n"
            "[dim]Type [bold white]help[/bold white] for commands[/dim]",
            title="[bold cyan]Habit Tracker[/bold cyan]",
            border_style="cyan",
        )
    )

    data = load_data()
    check_reminders(data)
    show_habits(data)

    while True:
        try:
            line = Prompt.ask("[bold cyan]>[/bold cyan]", default="")
            if not handle(line, data):
                console.print("[dim]Goodbye![/dim]")
                break
            data = load_data()
        except (KeyboardInterrupt, EOFError):
            console.print("\n[dim]Goodbye![/dim]")
            break


if __name__ == "__main__":
    main()

