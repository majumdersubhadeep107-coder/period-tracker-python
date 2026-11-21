
import os
import sqlite3
import calendar
from datetime import date, timedelta

from kivy.app import App
from kivy.core.window import Window
from kivy.metrics import dp, sp
from kivy.animation import Animation
from kivy.graphics import Color, RoundedRectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.spinner import Spinner
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.popup import Popup


# --------------------------------------------------
# DESIGN SYSTEM
# --------------------------------------------------

BG = (0.97, 0.95, 0.98, 1)
WHITE = (1, 1, 1, 1)
PINK = (0.83, 0.37, 0.57, 1)
DARK_PINK = (0.59, 0.24, 0.43, 1)
LIGHT_PINK = (1, 0.90, 0.94, 1)
LAVENDER = (0.92, 0.89, 0.97, 1)
DARK = (0.22, 0.19, 0.27, 1)
GREY = (0.53, 0.50, 0.57, 1)
PALE = (0.97, 0.96, 0.99, 1)


# --------------------------------------------------
# DATABASE
# Existing records are preserved.
# --------------------------------------------------

class Database:

    def __init__(self):
        os.makedirs("app", exist_ok=True)
        self.path = "app/period_tracker.db"
        self.setup()

    def connect(self):
        return sqlite3.connect(self.path)

    def setup(self):
        with self.connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS profile (
                    id INTEGER PRIMARY KEY,
                    name TEXT DEFAULT '',
                    age INTEGER DEFAULT 18
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS periods (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    start_date TEXT UNIQUE NOT NULL,
                    end_date TEXT
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS journal (
                    entry_date TEXT PRIMARY KEY,
                    mood TEXT,
                    symptoms TEXT,
                    flow TEXT,
                    notes TEXT
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    id INTEGER PRIMARY KEY,
                    cycle_length INTEGER DEFAULT 28,
                    period_length INTEGER DEFAULT 5,
                    reminders INTEGER DEFAULT 1,
                    reminder_days INTEGER DEFAULT 2
                )
            """)

            db.execute(
                "INSERT OR IGNORE INTO profile (id) VALUES (1)"
            )

            db.execute(
                "INSERT OR IGNORE INTO settings (id) VALUES (1)"
            )

    def get_profile(self):
        with self.connect() as db:
            return db.execute(
                "SELECT name, age FROM profile WHERE id=1"
            ).fetchone()

    def save_profile(self, name, age):
        with self.connect() as db:
            db.execute(
                "UPDATE profile SET name=?, age=? WHERE id=1",
                (name, age)
            )

    def get_settings(self):
        with self.connect() as db:
            return db.execute("""
                SELECT reminders, reminder_days
                FROM settings WHERE id=1
            """).fetchone()

    def save_settings(self, reminders, days):
        with self.connect() as db:
            db.execute("""
                UPDATE settings
                SET reminders=?, reminder_days=?
                WHERE id=1
            """, (reminders, days))

    def get_periods(self):
        with self.connect() as db:
            return db.execute("""
                SELECT start_date, end_date
                FROM periods
                ORDER BY start_date DESC
            """).fetchall()

    def save_period(self, start, end):
        """Insert a new period or update one with the same start date."""
        with self.connect() as db:
            db.execute("""
                INSERT INTO periods (start_date, end_date)
                VALUES (?, ?)
                ON CONFLICT(start_date)
                DO UPDATE SET end_date=excluded.end_date
            """, (start, end))

    def update_period(self, old_start, new_start, new_end):
        """Update the selected existing period, including its start date."""
        with self.connect() as db:
            db.execute("""
                UPDATE periods
                SET start_date=?, end_date=?
                WHERE start_date=?
            """, (new_start, new_end, old_start))

    def save_journal(self, entry_date, mood, symptoms, flow, notes):
        with self.connect() as db:
            db.execute("""
                INSERT OR REPLACE INTO journal
                (entry_date, mood, symptoms, flow, notes)
                VALUES (?, ?, ?, ?, ?)
            """, (entry_date, mood, symptoms, flow, notes))

    def get_journal(self, entry_date):
        with self.connect() as db:
            return db.execute("""
                SELECT mood, symptoms, flow, notes
                FROM journal WHERE entry_date=?
            """, (entry_date,)).fetchone()


# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

class PeriodTrackerApp(App):

    def build(self):
        Window.clearcolor = BG
        Window.size = (400, 780)

        self.db = Database()
        self.fields = {}
        self.editing_start_date = None

        today = date.today()
        self.calendar_year = today.year
        self.calendar_month = today.month

        self.manager = ScreenManager()

        for name in [
            "home", "calendar", "insights",
            "journal", "settings"
        ]:
            self.manager.add_widget(Screen(name=name))

        self.manager.bind(current=self.on_screen_change)

        root = BoxLayout(
            orientation="vertical",
            padding=dp(12),
            spacing=dp(8)
        )

        root.add_widget(self.manager)
        root.add_widget(self.navigation())

        self.refresh_page("home")
        self.manager.current = "home"

        return root

    # --------------------------------------------------
    # UI HELPERS
    # --------------------------------------------------

    def label(self, text, size=14, color=DARK,
              bold=False, height=35, center=False):

        lbl = Label(
            text=str(text),
            font_size=sp(size),
            color=color,
            bold=bold,
            halign="center" if center else "left",
            valign="middle",
            size_hint_y=None,
            height=dp(height),
            text_size=(dp(320), None)
        )

        lbl.bind(
            width=lambda obj, value:
            setattr(obj, "text_size", (max(value, dp(40)), None))
        )

        return lbl

    def button(self, text, callback, color=PINK, height=48):
        return Button(
            text=text,
            size_hint_y=None,
            height=dp(height),
            background_normal="",
            background_down="",
            background_color=color,
            color=WHITE,
            font_size=sp(14),
            bold=True,
            on_release=lambda instance: callback()
        )

    def card(self, widgets, color=WHITE):
        box = BoxLayout(
            orientation="vertical",
            padding=dp(15),
            spacing=dp(7),
            size_hint_y=None
        )

        box.bind(minimum_height=box.setter("height"))

        with box.canvas.before:
            Color(*color)
            rectangle = RoundedRectangle(
                pos=box.pos,
                size=box.size,
                radius=[dp(18)]
            )

        box.bind(
            pos=lambda obj, value:
            setattr(rectangle, "pos", value),
            size=lambda obj, value:
            setattr(rectangle, "size", value)
        )

        for widget in widgets:
            box.add_widget(widget)

        return box

    def field(self, key, title, value="", multiline=False):
        box = BoxLayout(
            orientation="vertical",
            spacing=dp(5),
            size_hint_y=None,
            height=dp(116 if multiline else 82)
        )

        box.add_widget(
            self.label(title, 13, DARK_PINK, True, 25)
        )

        text_field = TextInput(
            text=str(value or ""),
            hint_text=title,
            multiline=multiline,
            size_hint_y=None,
            height=dp(78 if multiline else 48),
            font_size=sp(14),
            foreground_color=DARK,
            background_normal="",
            background_active="",
            background_color=WHITE,
            cursor_color=PINK,
            padding=[dp(13), dp(12)],
            write_tab=False
        )

        box.add_widget(text_field)
        self.fields[key] = text_field

        return box

    def dropdown(self, key, title, options, selected):
        box = BoxLayout(
            orientation="vertical",
            spacing=dp(5),
            size_hint_y=None,
            height=dp(76)
        )

        box.add_widget(
            self.label(title, 13, DARK_PINK, True, 25)
        )

        spinner = Spinner(
            text=str(selected),
            values=options,
            size_hint_y=None,
            height=dp(46),
            font_size=sp(14),
            background_normal="",
            background_color=LAVENDER,
            color=DARK
        )

        box.add_widget(spinner)
        self.fields[key] = spinner

        return box

    def show_message(self, title, message):
        popup_content = BoxLayout(
            orientation="vertical",
            padding=dp(15),
            spacing=dp(12)
        )

        popup_content.add_widget(
            Label(
                text=message,
                color=DARK,
                halign="center",
                valign="middle"
            )
        )

        close = Button(
            text="Got it",
            size_hint_y=None,
            height=dp(44),
            background_normal="",
            background_color=PINK,
            color=WHITE
        )

        popup = Popup(
            title=title,
            content=popup_content,
            size_hint=(0.86, 0.36),
            title_color=DARK_PINK
        )

        close.bind(on_release=popup.dismiss)
        popup_content.add_widget(close)
        popup.open()

    def page(self, title, subtitle):
        screen = self.manager.get_screen(self.manager.current)
        screen.clear_widgets()
        self.fields = {}

        scroll = ScrollView(do_scroll_x=False)

        content = BoxLayout(
            orientation="vertical",
            spacing=dp(13),
            padding=[dp(8), dp(8), dp(8), dp(24)],
            size_hint_y=None
        )

        content.bind(minimum_height=content.setter("height"))

        content.add_widget(
            self.label(title, 25, DARK_PINK, True, 46)
        )

        content.add_widget(
            self.label(subtitle, 12, GREY, False, 34)
        )

        scroll.add_widget(content)
        screen.add_widget(scroll)

        return content

    # --------------------------------------------------
    # NAVIGATION
    # --------------------------------------------------

    def navigation(self):
        nav = BoxLayout(
            size_hint_y=None,
            height=dp(64),
            spacing=dp(4)
        )

        self.nav_buttons = {}

        items = [
            ("⌂", "Home", "home"),
            ("▦", "Calendar", "calendar"),
            ("♡", "Insights", "insights"),
            ("✎", "Journal", "journal"),
            ("⚙", "Settings", "settings")
        ]

        for icon, title, name in items:
            btn = Button(
                text=f"{icon}\n{title}",
                font_size=sp(11),
                background_normal="",
                background_color=WHITE,
                color=GREY,
                on_release=lambda instance, page=name:
                self.change_screen(page)
            )

            nav.add_widget(btn)
            self.nav_buttons[name] = btn

        return nav

    def change_screen(self, name):
        self.manager.current = name

    def on_screen_change(self, instance, name):
        if not hasattr(self, "nav_buttons"):
            return

        for page, btn in self.nav_buttons.items():
            if page == name:
                btn.background_color = LAVENDER
                btn.color = DARK_PINK
                btn.bold = True
            else:
                btn.background_color = WHITE
                btn.color = GREY
                btn.bold = False

        # Rebuild the page every time it is opened.
        # This reloads all saved records and recalculates statistics.
        self.refresh_page(name)

    def refresh_page(self, name):
        if name == "home":
            self.home_page()
        elif name == "calendar":
            self.calendar_page()
        elif name == "insights":
            self.insights_page()
        elif name == "journal":
            self.journal_page()
        elif name == "settings":
            self.settings_page()

    # --------------------------------------------------
    # AUTOMATIC CYCLE CALCULATIONS
    # --------------------------------------------------

    def cycle_information(self):
        periods = self.db.get_periods()

        starts = sorted({
            date.fromisoformat(row[0])
            for row in periods
        })

        intervals = [
            (starts[i] - starts[i - 1]).days
            for i in range(1, len(starts))
        ]

        valid_intervals = [
            value for value in intervals
            if 15 <= value <= 60
        ]

        if valid_intervals:
            average = round(
                sum(valid_intervals) / len(valid_intervals)
            )
        else:
            average = 28

        next_period = None

        if starts:
            next_period = starts[-1] + timedelta(days=average)

        return starts, average, next_period

    def average_period_length(self):
        periods = self.db.get_periods()
        lengths = []

        for start, end in periods:
            if not end:
                continue

            days = (
                date.fromisoformat(end) -
                date.fromisoformat(start)
            ).days + 1

            if 1 <= days <= 14:
                lengths.append(days)

        if lengths:
            return round(sum(lengths) / len(lengths)), len(lengths)

        return 5, 0

    def is_period_day(self, selected_date):
        for start_text, end_text in self.db.get_periods():
            start = date.fromisoformat(start_text)
            end = date.fromisoformat(end_text) if end_text else start

            if start <= selected_date <= end:
                return True

        return False

    # --------------------------------------------------
    # HOME
    # --------------------------------------------------

    def home_page(self):
        content = self.page(
            "Welcome ♡",
            "Your personal cycle and wellness dashboard."
        )

        profile = self.db.get_profile()
        name = profile[0] or "there"
        age = profile[1]

        content.add_widget(self.card([
            self.label(
                f"Hello, {name} 🌷",
                23, DARK_PINK, True, 42
            ),
            self.label(
                f"Your personal wellness space  •  Age {age}",
                12, GREY
            ),
            self.label(
                "Take a moment for yourself today.",
                13, DARK
            )
        ], LIGHT_PINK))

        # Recalculate using the latest database records.
        starts, average, next_period = self.cycle_information()
        avg_period, recorded_count = self.average_period_length()

        next_text = (
            next_period.strftime("%d %B %Y")
            if next_period else "Not available"
        )

        last_text = (
            starts[-1].strftime("%d %B %Y")
            if starts else "No period recorded yet"
        )

        content.add_widget(self.card([
            self.label(
                "YOUR CYCLE OVERVIEW",
                12, GREY, True
            ),
            self.label(
                next_text,
                25, DARK_PINK, True, 43
            ),
            self.label(
                "Estimated next period",
                12, GREY
            ),
            self.label(
                f"Last period started: {last_text}",
                13, DARK
            ),
            self.label(
                f"Average cycle: {average} days",
                13, DARK
            ),
            self.label(
                f"Average period duration: {avg_period} days",
                13, DARK
            ),
            self.label(
                "Estimates improve as you record more cycles.",
                11, GREY
            )
        ], LAVENDER))

        content.add_widget(
            self.label("Quick actions", 19, DARK, True)
        )

        content.add_widget(
            self.button(
                "＋  Record a period",
                lambda: self.change_screen("calendar")
            )
        )

        content.add_widget(
            self.button(
                "♡  Open daily journal",
                lambda: self.change_screen("journal"),
                DARK_PINK
            )
        )

        content.add_widget(
            self.label("Personal profile", 19, DARK, True)
        )

        content.add_widget(
            self.field("name", "Your name", profile[0])
        )

        content.add_widget(
            self.field("age", "Your age", profile[1])
        )

        content.add_widget(
            self.button("Save profile", self.save_profile)
        )

    def save_profile(self):
        name = self.fields["name"].text.strip()

        try:
            age = int(self.fields["age"].text)
            if not 10 <= age <= 100:
                raise ValueError
        except ValueError:
            self.show_message(
                "Invalid age",
                "Please enter an age between 10 and 100."
            )
            return

        if not name:
            self.show_message(
                "Missing name",
                "Please enter your name."
            )
            return

        self.db.save_profile(name, age)
        self.show_message(
            "Profile updated",
            "Your profile has been saved."
        )
        self.refresh_page("home")

    # --------------------------------------------------
    # CALENDAR
    # --------------------------------------------------

    def change_month(self, amount):
        month = self.calendar_month + amount

        if month < 1:
            self.calendar_month = 12
            self.calendar_year -= 1
        elif month > 12:
            self.calendar_month = 1
            self.calendar_year += 1
        else:
            self.calendar_month = month

        self.refresh_page("calendar")

    def select_calendar_day(self, day):
        selected = date(
            self.calendar_year,
            self.calendar_month,
            day
        )

        if "period_start" in self.fields:
            self.fields["period_start"].text = selected.isoformat()

    def load_period_for_edit(self, selected_start):
        if selected_start == "Select a record to edit":
            self.editing_start_date = None
            return

        matching = [
            (start, end)
            for start, end in self.db.get_periods()
            if start == selected_start
        ]

        if not matching:
            return

        start, end = matching[0]
        self.editing_start_date = start

        if "period_start" in self.fields:
            self.fields["period_start"].text = start

        if "period_end" in self.fields:
            self.fields["period_end"].text = end or ""

        self.show_message(
            "Record selected",
            "You can now change the dates and save the updated record."
        )

    def calendar_widget(self):
        outer = BoxLayout(
            orientation="vertical",
            spacing=dp(8),
            padding=dp(10),
            size_hint_y=None
        )

        outer.bind(minimum_height=outer.setter("height"))

        header = BoxLayout(
            size_hint_y=None,
            height=dp(42),
            spacing=dp(8)
        )

        previous = Button(
            text="‹",
            size_hint_x=None,
            width=dp(45),
            background_normal="",
            background_color=LAVENDER,
            color=DARK_PINK,
            font_size=sp(23)
        )

        previous.bind(
            on_release=lambda instance: self.change_month(-1)
        )

        month_name = calendar.month_name[self.calendar_month]

        month_label = Label(
            text=f"{month_name} {self.calendar_year}",
            color=DARK_PINK,
            bold=True,
            font_size=sp(17)
        )

        following = Button(
            text="›",
            size_hint_x=None,
            width=dp(45),
            background_normal="",
            background_color=LAVENDER,
            color=DARK_PINK,
            font_size=sp(23)
        )

        following.bind(
            on_release=lambda instance: self.change_month(1)
        )

        header.add_widget(previous)
        header.add_widget(month_label)
        header.add_widget(following)
        outer.add_widget(header)

        weekdays = GridLayout(
            cols=7,
            size_hint_y=None,
            height=dp(30)
        )

        for day_name in ["M", "T", "W", "T", "F", "S", "S"]:
            weekdays.add_widget(
                Label(
                    text=day_name,
                    color=GREY,
                    bold=True,
                    font_size=sp(12)
                )
            )

        outer.add_widget(weekdays)

        month_grid = GridLayout(
            cols=7,
            spacing=dp(3),
            size_hint_y=None,
            row_default_height=dp(43),
            row_force_default=True
        )

        month_grid.bind(
            minimum_height=month_grid.setter("height")
        )

        first_weekday, number_of_days = calendar.monthrange(
            self.calendar_year,
            self.calendar_month
        )

        for _ in range(first_weekday):
            month_grid.add_widget(Label(text=""))

        today = date.today()

        for day in range(1, number_of_days + 1):
            selected = date(
                self.calendar_year,
                self.calendar_month,
                day
            )

            period_day = self.is_period_day(selected)

            if period_day:
                cell_color = PINK
                text_color = WHITE
            elif selected == today:
                cell_color = LAVENDER
                text_color = DARK_PINK
            else:
                cell_color = PALE
                text_color = DARK

            day_button = Button(
                text=str(day),
                background_normal="",
                background_down="",
                background_color=cell_color,
                color=text_color,
                font_size=sp(13),
                bold=(selected == today or period_day)
            )

            day_button.bind(
                on_release=lambda instance, value=day:
                self.select_calendar_day(value)
            )

            month_grid.add_widget(day_button)

        outer.add_widget(month_grid)

        month_grid.opacity = 0
        Animation(opacity=1, duration=0.22).start(month_grid)

        return outer

    def calendar_page(self):
        self.editing_start_date = None

        content = self.page(
            "Cycle Calendar",
            "Track your period dates and follow your cycle history."
        )

        content.add_widget(self.card([
            self.label(
                "MONTHLY CALENDAR",
                12, GREY, True
            ),
            self.label(
                "Pink marks recorded period days. Lavender marks today.",
                11, GREY
            ),
            self.calendar_widget()
        ], WHITE))

        content.add_widget(self.card([
            self.label(
                "Record your period",
                20, DARK_PINK, True, 35
            ),
            self.label(
                "Select a date on the calendar or enter it below.",
                12, GREY
            )
        ], LIGHT_PINK))

        # Select an existing record before editing it.
        existing_periods = self.db.get_periods()
        edit_options = ["Select a record to edit"] + [
            start for start, end in existing_periods
        ]

        edit_box = BoxLayout(
            orientation="vertical",
            spacing=dp(5),
            size_hint_y=None,
            height=dp(76)
        )

        edit_box.add_widget(
            self.label(
                "EDIT AN EXISTING PERIOD",
                13, DARK_PINK, True, 25
            )
        )

        edit_spinner = Spinner(
            text="Select a record to edit",
            values=edit_options,
            size_hint_y=None,
            height=dp(46),
            font_size=sp(13),
            background_normal="",
            background_color=LAVENDER,
            color=DARK
        )

        edit_spinner.bind(
            text=lambda instance, value:
            self.load_period_for_edit(value)
        )

        edit_box.add_widget(edit_spinner)
        self.fields["edit_record"] = edit_spinner
        content.add_widget(edit_box)

        content.add_widget(
            self.field(
                "period_start",
                "PERIOD START DATE",
                date.today().isoformat()
            )
        )

        content.add_widget(
            self.field(
                "period_end",
                "PERIOD END DATE",
                ""
            )
        )

        content.add_widget(
            self.button(
                "Save period dates",
                self.save_period
            )
        )

        starts, average, prediction = self.cycle_information()

        prediction_text = (
            prediction.strftime("%d %B %Y")
            if prediction else "Not available"
        )

        content.add_widget(self.card([
            self.label(
                "Next period estimate",
                15, DARK_PINK, True
            ),
            self.label(
                prediction_text,
                21, DARK, True
            ),
            self.label(
                f"Calculated using an average cycle of {average} days.",
                11, GREY
            )
        ], LAVENDER))

        content.add_widget(
            self.label("Period history", 19, DARK, True)
        )

        periods = self.db.get_periods()

        if not periods:
            content.add_widget(
                self.label(
                    "Your recorded periods will appear here.",
                    13, GREY
                )
            )

        for start, end in periods[:12]:
            end_text = end if end else "Not entered"

            content.add_widget(self.card([
                self.label(
                    f"Start date  •  {start}",
                    14, DARK_PINK, True
                ),
                self.label(
                    f"End date  •  {end_text}",
                    12, GREY
                )
            ]))

    def save_period(self):
        start_text = self.fields["period_start"].text.strip()
        end_text = self.fields["period_end"].text.strip()

        old_start = self.editing_start_date

        try:
            start = date.fromisoformat(start_text)
            end = date.fromisoformat(end_text) if end_text else None
        except ValueError:
            self.show_message(
                "Invalid date",
                "Use YYYY-MM-DD, for example 2026-11-21."
            )
            return

        if start > date.today():
            self.show_message(
                "Check start date",
                "A period start date cannot be in the future."
            )
            return

        if end and end < start:
            self.show_message(
                "Invalid dates",
                "The end date cannot be before the start date."
            )
            return

        if end and end > date.today():
            self.show_message(
                "Check end date",
                "A period end date cannot be in the future."
            )
            return

        if end and (end - start).days > 14:
            self.show_message(
                "Check dates",
                "Please check the dates. The duration is unusually long."
            )
            return

        new_end_date = end if end else start

        for existing_start, existing_end in self.db.get_periods():
            # Do not compare the record being edited against itself.
            if old_start and existing_start == old_start:
                continue

            # Prevent two records with the same start date.
            if existing_start == start_text:
                self.show_message(
                    "Record already exists",
                    "A period with this start date already exists. "
                    "Select that record from the edit list instead."
                )
                return

            existing_start_date = date.fromisoformat(existing_start)
            existing_end_date = (
                date.fromisoformat(existing_end)
                if existing_end else existing_start_date
            )

            if (
                start <= existing_end_date
                and new_end_date >= existing_start_date
            ):
                self.show_message(
                    "Overlapping dates",
                    "These dates overlap another recorded period."
                )
                return

        # Update the selected record, or insert/update by start date.
        try:
            if old_start:
                self.db.update_period(
                    old_start,
                    start_text,
                    end_text or None
                )
            else:
                self.db.save_period(
                    start_text,
                    end_text or None
                )
        except sqlite3.IntegrityError:
            self.show_message(
                "Unable to save",
                "Another period already uses this start date."
            )
            return

        self.editing_start_date = None

        self.show_message(
            "Period saved",
            "Your period dates have been saved successfully."
        )

        # Rebuild calendar and history using the updated database.
        self.refresh_page("calendar")

    # --------------------------------------------------
    # INSIGHTS
    # --------------------------------------------------

    def insights_page(self):
        content = self.page(
            "Your Insights",
            "Understand your cycle patterns through your records."
        )

        # Always calculate again when this page is opened.
        periods = self.db.get_periods()
        starts, average, prediction = self.cycle_information()
        avg_period, recorded_periods = self.average_period_length()

        valid_intervals = [
            (starts[i] - starts[i - 1]).days
            for i in range(1, len(starts))
            if 15 <= (starts[i] - starts[i - 1]).days <= 60
        ]

        content.add_widget(self.card([
            self.label(
                "AVERAGE CYCLE LENGTH",
                12, GREY, True
            ),
            self.label(
                f"{average} days",
                29, DARK_PINK, True, 45
            ),
            self.label(
                (
                    f"Calculated from {len(valid_intervals)} "
                    "recorded cycle interval(s)."
                    if valid_intervals
                    else "Using a 28-day estimate until enough history is available."
                ),
                11, GREY
            )
        ], LAVENDER))

        content.add_widget(self.card([
            self.label(
                "AVERAGE PERIOD DURATION",
                12, GREY, True
            ),
            self.label(
                f"{avg_period} days",
                29, DARK_PINK, True, 45
            ),
            self.label(
                (
                    f"Based on {recorded_periods} recorded period(s)."
                    if recorded_periods
                    else "Using a 5-day estimate until completed periods are recorded."
                ),
                11, GREY
            )
        ]))

        content.add_widget(self.card([
            self.label(
                "PERIODS RECORDED",
                12, GREY, True
            ),
            self.label(
                str(len(periods)),
                29, DARK_PINK, True, 45
            ),
            self.label(
                "Total period records in your calendar.",
                11, GREY
            )
        ], LIGHT_PINK))

        prediction_text = (
            prediction.strftime("%d %B %Y")
            if prediction else "Not available"
        )

        content.add_widget(self.card([
            self.label(
                "NEXT PREDICTED PERIOD",
                12, GREY, True
            ),
            self.label(
                prediction_text,
                22, DARK_PINK, True, 42
            ),
            self.label(
                "An estimate based on your recorded cycle history.",
                11, GREY
            )
        ], LAVENDER))

        if not valid_intervals:
            content.add_widget(self.label(
                "Record at least two different period start dates "
                "to calculate your personal average cycle.",
                12, GREY, False, 55
            ))

    # --------------------------------------------------
    # JOURNAL
    # --------------------------------------------------

    def journal_page(self):
        content = self.page(
            "Daily Journal",
            "A private space to record how you feel."
        )

        today = date.today().isoformat()
        saved = self.db.get_journal(today)

        if saved:
            mood, symptoms, flow, notes = saved
        else:
            mood, symptoms, flow, notes = (
                "Happy", "", "None", ""
            )

        content.add_widget(self.card([
            self.label(
                "Today's check-in",
                20, DARK_PINK, True
            ),
            self.label(
                date.today().strftime("%A, %d %B %Y"),
                13, GREY
            ),
            self.label(
                "Small daily notes can help you understand your patterns.",
                12, DARK
            )
        ], LIGHT_PINK))

        content.add_widget(
            self.dropdown(
                "mood",
                "HOW ARE YOU FEELING?",
                [
                    "Happy", "Calm", "Sad", "Anxious",
                    "Irritated", "Tired", "Low", "Other"
                ],
                mood or "Happy"
            )
        )

        content.add_widget(
            self.field(
                "symptoms",
                "SYMPTOMS",
                symptoms or ""
            )
        )

        content.add_widget(
            self.dropdown(
                "flow",
                "PERIOD FLOW",
                ["None", "Light", "Medium", "Heavy"],
                flow or "None"
            )
        )

        content.add_widget(
            self.field(
                "notes",
                "PERSONAL NOTES",
                notes or "",
                multiline=True
            )
        )

        content.add_widget(
            self.button(
                "Save today's entry",
                self.save_journal
            )
        )

        content.add_widget(self.card([
            self.label(
                "Your journal stays on this device.",
                12, DARK_PINK, True
            ),
            self.label(
                "You can update today's entry whenever you need.",
                11, GREY
            )
        ], LAVENDER))

    def save_journal(self):
        today = date.today().isoformat()

        self.db.save_journal(
            today,
            self.fields["mood"].text,
            self.fields["symptoms"].text.strip(),
            self.fields["flow"].text,
            self.fields["notes"].text.strip()
        )

        self.show_message(
            "Entry saved",
            "Your journal entry has been saved."
        )

        self.refresh_page("journal")

    # --------------------------------------------------
    # SETTINGS
    # --------------------------------------------------

    def settings_page(self):
        content = self.page(
            "Settings",
            "Manage your app preferences."
        )

        reminders, days = self.db.get_settings()

        content.add_widget(self.card([
            self.label(
                "Automatic cycle tracking",
                18, DARK_PINK, True
            ),
            self.label(
                "Your average cycle length and period duration "
                "are calculated automatically from your recorded dates.",
                12, DARK
            ),
            self.label(
                "No manual cycle-length settings are needed.",
                12, GREY, True
            )
        ], LAVENDER))

        content.add_widget(
            self.label(
                "Reminder preferences",
                19, DARK, True
            )
        )

        content.add_widget(
            self.dropdown(
                "reminders",
                "PERIOD REMINDERS",
                ["On", "Off"],
                "On" if reminders else "Off"
            )
        )

        content.add_widget(
            self.dropdown(
                "reminder_days",
                "REMIND ME BEFORE MY PREDICTED PERIOD",
                ["1", "2", "3"],
                str(days)
            )
        )

        content.add_widget(
            self.button(
                "Save preferences",
                self.save_settings
            )
        )

        content.add_widget(self.card([
            self.label(
                "Privacy and data",
                18, DARK_PINK, True
            ),
            self.label(
                "Your records are stored in a local SQLite database "
                "inside this project. This version does not send "
                "your records to an online server.",
                12, DARK
            ),
            self.label(
                "The local database is not encrypted in this version. "
                "Protect access to the device and project files.",
                11, GREY
            )
        ]))

        content.add_widget(self.card([
            self.label(
                "About predictions",
                16, DARK_PINK, True
            ),
            self.label(
                "Cycle predictions are estimates, not confirmed dates. "
                "They should not be used as contraception or as a "
                "medical diagnosis.",
                12, DARK
            )
        ], LIGHT_PINK))

        content.add_widget(self.label(
            "Reminder preferences are saved, but actual Android "
            "notifications have not been implemented yet.",
            11, GREY, False, 55
        ))

    def save_settings(self):
        try:
            days = int(self.fields["reminder_days"].text)

            if days not in [1, 2, 3]:
                raise ValueError

        except ValueError:
            self.show_message(
                "Invalid preference",
                "Choose a reminder between 1 and 3 days."
            )
            return

        reminders = (
            1 if self.fields["reminders"].text == "On" else 0
        )

        self.db.save_settings(reminders, days)

        self.show_message(
            "Preferences saved",
            "Your reminder preferences have been updated."
        )

        self.refresh_page("settings")


# --------------------------------------------------
# RUN APPLICATION
# --------------------------------------------------

if __name__ == "__main__":
    PeriodTrackerApp().run()

