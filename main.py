from datetime import date, datetime, timedelta
from threading import Thread
from decimal import Decimal
from pathlib import Path
import sqlite3
import json

from kivy.config import Config

Config.set("graphics", "multisamples", "4")

from kivy.app import App
from kivy.clock import Clock
from kivy.utils import platform
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.popup import Popup
from kivy.uix.progressbar import ProgressBar
from kivy.uix.scrollview import ScrollView

from ledger import Ledger, filter_history, piastres, summarize
from sms_import import read_inbox
from csv_export import save_android, save_desktop, transaction_csv
from reports import available_money, chart_buckets, period_bounds
from ui import (
    CHART_COLORS, FlowChart, SpendingRing, WHITE, button, card, money, navigation,
    arrange, input_field, language_button, palette, select, show_text, text, theme, transaction_row, voice_button,
)

from voice_entry import LANGUAGES, dictate, parse_draft
from security import PinGate, normalized_pin, valid_pin
from planning import answer as answer_question
from feedback import CONTACT_EMAIL, CONTACT_NAME, feedback_uri, open_email
from locale_ui import LANGUAGE_NAMES, VOICE_DEFAULT, display, month_caption, normalized_amount, rtl, set_language, translate as tr

CATEGORIES = ("Food", "Transport", "Housing", "Bills", "Health", "Shopping", "Salary", "Other")
PERIODS = ("Day", "Week", "Month", "Year")


class BudgetApp(App):
    title = "Personal Budget Controller"

    def build(self):
        Window.softinput_mode = "below_target"
        path = Path(self.user_data_dir)
        path.mkdir(parents=True, exist_ok=True)
        self.settings = path / "preferences.json"
        try:
            self.prefs = json.loads(self.settings.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.prefs = {}
        set_language(self.prefs.get("language", "en"))
        self.apply_theme()
        self.ledger = Ledger(path / "ledger.sqlite3")
        self.pin_gate = PinGate(path / "security.sqlite3")
        self.locked = self.pin_gate.enabled()
        self.set_window_privacy(self.locked)
        self.paused_editor = None
        self.active_editor = None
        self.sms_opt_in = path / "sms-enabled"
        self.sms_running = False
        self.sms_status = ""
        if platform == "android":
            self.import_count = self.ledger.import_count()
            Clock.schedule_interval(self.check_background_imports, 1)
            Clock.schedule_once(self.sync_sms, 1)
        self.month = date.today().replace(day=1)
        self.page = "Overview"
        self.chat_messages = []
        self.chat_period = "Month"
        self.period = "Month"
        self.anchor = date.today()
        self.export_status = ""
        self.export_pending = False
        self.history_query = ""
        self.history_range = None
        self.history_category = "All categories"
        self.history_type = "All types"
        self.root_box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(8))
        self.refresh()
        return self.root_box

    def apply_theme(self):
        theme(self.prefs.get("dark", False))
        Window.clearcolor = palette["paper"]

    def update_preferences(self, **changes):
        prefs = {**self.prefs, **changes}
        temporary = self.settings.with_suffix(".tmp")
        temporary.write_text(json.dumps(prefs), encoding="utf-8")
        temporary.replace(self.settings)
        self.prefs = prefs

    def toggle_theme(self):
        self.update_preferences(dark=not self.prefs.get("dark", False))
        self.apply_theme()
        self.refresh()

    def choose_language(self):
        panel = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        popup = self.dialog("Language", panel, size_hint=(.85, None), height=dp(218))

        def select_language(code):
            self.update_preferences(language=code, voice_language=VOICE_DEFAULT[code])
            set_language(code)
            popup.dismiss()
            self.refresh()

        for code, name in LANGUAGE_NAMES.items():
            panel.add_widget(button(name, lambda code=code: select_language(code),
                                    palette["control"], palette["ink"]))
        popup.open()

    def dialog(self, title, content, **kwargs):
        rendered, font = display(tr(title))
        return Popup(title=rendered, title_font=font or "Roboto", content=content,
                     title_color=palette["ink"], background="", background_color=palette["surface"],
                     separator_color=palette["grid"], **kwargs)

    def set_period(self, selector, period):
        self.period = period
        self.export_status = ""
        self.refresh()

    def switch(self, page, history_range=None):
        self.history_range = history_range
        if page == "Insights" and self.page != "Insights" and self.month != self.anchor.replace(day=1):
            self.anchor = self.month
        self.page = page
        self.refresh()

    def move_month(self, step):
        if self.page == "Insights":
            first, last = period_bounds(self.anchor, self.period)
            ordinal = first.toordinal() - 1 if step < 0 else last.toordinal() + 1
            if 1 <= ordinal <= date.max.toordinal():
                self.anchor = date.fromordinal(ordinal)
                self.month = self.anchor.replace(day=1)
                self.export_status = ""
            self.refresh()
            return
        self.history_range = None
        number = self.month.year * 12 + self.month.month - 1 + step
        year, month = divmod(number, 12)
        if 1 <= year <= 9999:
            self.month = date(year, month + 1, 1)
        self.refresh()

    def refresh(self):
        if self.locked:
            self.show_lock_screen()
            return
        root = self.root_box
        root.clear_widgets()
        heading = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        titles = BoxLayout(orientation="vertical")
        titles.add_widget(text("Personal Budget Controller", 12, palette["muted"], 18))
        titles.add_widget(text(self.page, 25, height=30, bold=True))
        toggle = button("Light" if self.prefs.get("dark", False) else "Dark", self.toggle_theme,
                        palette["control"], palette["ink"])
        toggle.size_hint_x = None
        toggle.width = dp(62)
        logo = Image(source=str(Path(__file__).parent / "icon.png"),
                     size_hint_x=None, width=dp(38), fit_mode="contain")
        arrange(heading, logo, titles, language_button(self.choose_language), toggle)
        root.add_widget(heading)
        months = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        previous = button("‹", lambda: self.move_month(-1), palette["surface"], palette["ink"])
        following = button("›", lambda: self.move_month(1), palette["surface"], palette["ink"])
        for control in (previous, following):
            control.size_hint_x = None
            control.width = dp(46)
        if self.page == "Insights":
            first, last = period_bounds(self.anchor, self.period)
            if self.period == "Year":
                caption = str(first.year)
            elif self.period == "Month":
                caption = month_caption(first)
            else:
                caption = first.isoformat() if first == last else f"{first.day} {tr(first.strftime('%b'))} – {last.day} {month_caption(last)}"
        elif self.page == "History" and self.history_range:
            first, last = self.history_range
            caption = f"{first.day} {month_caption(first)} – {last.day} {month_caption(last)}"
        else:
            caption = month_caption(self.month)
        arrange(months, previous, text(caption, height=48, align="center", bold=True), following)
        if self.page not in ("Goals", "Money chat"):
            root.add_widget(months)
        scroll = ScrollView(do_scroll_x=False)
        content = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12))
        content.bind(minimum_height=content.setter("height"))
        scroll.add_widget(content)
        root.add_widget(scroll)
        rows, _, limits = self.ledger.snapshot(self.month.strftime("%Y-%m"))
        income, expenses = summarize(rows)
        spending = sum(expenses.values())
        if self.page == "Overview":
            balance, held = self.ledger.balances(date.today())
            summary = card(content, gradient=True)
            summary.add_widget(text("Personal balance", 14, (.84, .92, .88, 1)))
            summary.add_widget(text(money(balance), 34, WHITE, 53, bold=True))
            summary.add_widget(text(f"{tr('Held for others')}  {money(held)}", 13, (.84, .92, .88, 1)))
            tiles = BoxLayout(spacing=dp(9), size_hint_y=None, height=dp(84))
            for name, value, color in (
                ("Income", income, palette["positive"]),
                ("Expenses", spending, palette["negative"]),
            ):
                metric = card(tiles)
                metric.padding = (dp(12), dp(10))
                metric.add_widget(text(name, 13, palette["muted"], 20))
                metric.add_widget(text(money(value), 18, color, 30, bold=True))
            content.add_widget(tiles)
            if income or spending:
                chart = card(content)
                chart.add_widget(text("Monthly cash flow", 17, bold=True))
                start, end = period_bounds(self.month, "Month")
                chart.add_widget(FlowChart(chart_buckets(rows, start, end, "Month"), height=64))
                chart.add_widget(text(f"{tr('Net')}  {money(income - spending)}", 13, palette["muted"]))
            tools = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
            arrange(tools, button("Goals", lambda: self.switch("Goals")),
                    button("Money chat", lambda: self.switch("Money chat"), palette["control"], palette["ink"]))
            content.add_widget(tools)
            content.add_widget(text("Recent activity", 19, bold=True))
            self.show_rows(content, rows[:5], "No transactions this month.")
            self.show_available(content, balance)
            security = card(content)
            security.add_widget(text("App security", 19, bold=True))
            security.add_widget(button("Manage PIN" if self.pin_gate.enabled() else "Set app PIN", self.pin_settings))
            if self.pin_gate.enabled():
                security.add_widget(button("Lock now", self.lock_app, palette["control"], palette["ink"]))
            contact = card(content)
            contact.add_widget(text("Feedback", 19, bold=True))
            contact.add_widget(text(tr("Developer: {name}", name=CONTACT_NAME), 14, palette["muted"]))
            contact.add_widget(button("Write feedback", self.feedback_form))
            if platform == "android":
                sms_label = "Disable SMS import" if self.sms_opt_in.exists() else "Enable SMS import"
                content.add_widget(button(sms_label, self.toggle_sms))
                if self.sms_opt_in.exists():
                    content.add_widget(button("SMS and notification permissions", self.allow_sms,
                                              palette["control"], palette["ink"]))
                if self.sms_status:
                    status = tr(self.sms_status[0], count=self.sms_status[1]) if isinstance(self.sms_status, tuple) else self.sms_status
                    content.add_widget(text(status, color=palette["muted"]))
        if self.page == "Goals":
            self.show_goals(content)
        elif self.page == "Money chat":
            self.show_chat(content, root)
        elif self.page == "Insights":
            self.show_insights(content)
        elif self.page == "Budgets":
            content.add_widget(button("Set category budget", self.budget_form))
            if not limits:
                content.add_widget(text("No budgets for this month.", color=palette["muted"]))
            if limits:
                total_planned = sum(limit for _, limit in limits)
                total_spent = sum(expenses.get(category, 0) for category, _ in limits)
                summary = card(content, palette["accent"])
                summary.add_widget(text("Budgeted categories", color=WHITE))
                summary.add_widget(text(tr("{spent} of {limit}", spent=money(total_spent), limit=money(total_planned)), 23, WHITE, 40))
            for category, limit_amount in limits:
                spent = expenses.get(category, 0)
                panel = card(content)
                panel.add_widget(text(category, 20))
                panel.add_widget(text(tr("{spent} spent of {limit}", spent=money(spent), limit=money(limit_amount)), color=palette["muted"]))
                panel.add_widget(ProgressBar(max=limit_amount, value=min(spent, limit_amount),
                                             size_hint_y=None, height=dp(12)))
                remaining = limit_amount - spent
                status = "remaining" if remaining >= 0 else "over budget"
                panel.add_widget(text(tr("{amount} " + status, amount=money(abs(remaining))), color=palette["accent"] if remaining >= 0 else palette["negative"]))
        elif self.page == "History":
            if self.history_range:
                rows = [row for row in self.ledger.rows_between(*self.history_range)
                        if not row["held"] and not row["needs_review"]]
            self.show_history(content, rows)
            root.add_widget(self.money_actions())
        if self.page == "Overview":
            root.add_widget(self.money_actions())
        root.add_widget(navigation(("Overview", "History", "Budgets", "Insights"), self.page, self.switch))

    def feedback_form(self):
        panel = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        panel.add_widget(text(tr("To: {email}", email=CONTACT_EMAIL), 12, palette["muted"], 35, wrap=True))
        message = input_field(hint_text="What would you like to share?", multiline=True)
        panel.add_widget(message)
        status = text("Your email app opens a draft for you to review and send.",
                      13, palette["muted"], 50, wrap=True)
        panel.add_widget(status)
        popup = self.dialog("Feedback", panel, size_hint=(.92, None), height=min(Window.height * .88, dp(400)))

        def draft():
            try:
                uri = feedback_uri(message.text, tr("Personal Budget Controller feedback"))
            except ValueError as error:
                show_text(status, str(error))
                return
            try:
                opened = open_email(uri, platform)
            except Exception:
                opened = False
            if not opened:
                show_text(status, "No email app could open the draft.")

        panel.add_widget(button("Open email draft", draft))
        popup.open()

    def money_actions(self):
        bar = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        arrange(bar, button("Add money", lambda: self.transaction_form(direction="Income")),
                button("Remove money", lambda: self.transaction_form(direction="Expense"),
                       palette["control"], palette["ink"]))
        return bar

    def set_window_privacy(self, enabled):
        if platform != "android":
            return
        from android.runnable import run_on_ui_thread
        from jnius import autoclass

        @run_on_ui_thread
        def apply():
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            flag = autoclass("android.view.WindowManager$LayoutParams").FLAG_SECURE
            if enabled:
                activity.getWindow().addFlags(flag)
            else:
                activity.getWindow().clearFlags(flag)

        apply()

    def pin_input(self):
        return input_field(multiline=False, password=True, input_type="number",
                           write_tab=False, size_hint_y=None, height=dp(44), hint_text="Six-digit PIN")

    def lock_app(self, resume_editor=False):
        if self.locked or not self.pin_gate.enabled():
            return
        self.paused_editor = self.active_editor if resume_editor else None
        self.locked = True
        for child in list(Window.children):
            if isinstance(child, Popup):
                child.dismiss(force=True, animation=False)
        self.refresh()

    def show_lock_screen(self):
        root = self.root_box
        root.clear_widgets()
        root.add_widget(BoxLayout(size_hint_y=.4))
        panel = card(root, gradient=True)
        panel.add_widget(Image(source=str(Path(__file__).parent / "icon.png"), size_hint_y=None,
                               height=dp(58), fit_mode="contain"))
        panel.add_widget(text("App locked", 23, WHITE, 36, bold=True, align="center"))
        panel.add_widget(text("Enter your six-digit PIN to continue.", 13, WHITE, 35, wrap=True, align="center"))
        pin = self.pin_input()
        panel.add_widget(pin)
        status = text("", 13, WHITE, 37, wrap=True, align="center")
        panel.add_widget(status)

        def unlock():
            success, wait = self.pin_gate.verify(pin.text)
            pin.text = ""
            if not success:
                show_text(status, tr("Try again in {seconds} seconds.", seconds=wait) if wait else "Incorrect PIN.")
                return
            self.locked = False
            self.refresh()
            editor, self.paused_editor = self.paused_editor, None
            if editor:
                self.active_editor = editor
                editor.open()
            if platform == "android":
                self.sync_sms()

        pin.bind(on_text_validate=lambda *_: unlock())
        panel.add_widget(button("Unlock", unlock))
        root.add_widget(BoxLayout(size_hint_y=.6))

    def pin_settings(self):
        if not self.pin_gate.enabled():
            self.new_pin_form()
            return
        current = self.pin_input()
        panel = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(7))
        panel.add_widget(text("Current PIN", 13, height=24))
        panel.add_widget(current)
        status = text("", 13, palette["negative"], 28)
        panel.add_widget(status)
        popup = self.dialog("Manage PIN", panel, size_hint=(.89, None), height=dp(264))

        def authorize(remove=False):
            success, wait = self.pin_gate.verify(current.text)
            current.text = ""
            if not success:
                show_text(status, tr("Try again in {seconds} seconds.", seconds=wait) if wait else "Incorrect PIN.")
                return
            popup.dismiss()
            if remove:
                self.pin_gate.disable()
                self.set_window_privacy(False)
                self.refresh()
            else:
                self.new_pin_form()

        panel.add_widget(button("Change PIN", authorize))
        panel.add_widget(button("Remove PIN", lambda: authorize(remove=True), palette["control"], palette["ink"]))
        popup.open()

    def new_pin_form(self):
        first = self.pin_input()
        second = self.pin_input()

        def save():
            if not valid_pin(first.text):
                raise ValueError("Enter exactly six digits.")
            if normalized_pin(first.text) != normalized_pin(second.text):
                raise ValueError("PINs do not match.")
            self.pin_gate.set_pin(first.text)
            self.set_window_privacy(True)

        self.form("Set app PIN", [("New PIN", first), ("Confirm PIN", second)], save)

    def toggle_sms(self):
        if self.sms_opt_in.exists():
            self.sms_opt_in.unlink()
            self.sms_status = "SMS import disabled."
            self.refresh()
            return
        content = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(6))
        message = text(
            "Read the last 30 days of SMS to find payment alerts. "
            "Only recognized transactions are saved on this device.", height=83, wrap=True
        )
        content.add_widget(message)
        dialog = self.dialog("Import payment alerts?", content, size_hint=(.9, None), height=dp(242))

        def enable():
            dialog.dismiss()
            self.allow_sms()

        content.add_widget(button("Allow SMS import", enable))
        content.add_widget(button("Cancel", dialog.dismiss, palette["control"]))
        dialog.open()

    def allow_sms(self):
        from android.permissions import Permission, check_permission, request_permissions
        from jnius import autoclass

        notifications = "android.permission.POST_NOTIFICATIONS"
        sdk = autoclass("android.os.Build$VERSION").SDK_INT

        def permission_result(_, results):
            def finish(_):
                if check_permission(Permission.READ_SMS):
                    self.sms_opt_in.touch()
                    self.sync_sms()
                    if not check_permission(Permission.RECEIVE_SMS):
                        self.sms_status = "New SMS import needs permission for background delivery."
                    if sdk >= 33 and not check_permission(notifications):
                        request_permissions([notifications])
                else:
                    self.sms_status = "Android did not grant SMS access."
                self.refresh()

            Clock.schedule_once(finish)

        request_permissions([Permission.READ_SMS, Permission.RECEIVE_SMS], permission_result)

    def check_background_imports(self, *_):
        if self.locked or not self.sms_opt_in.exists():
            return
        try:
            count = self.ledger.import_count()
        except sqlite3.Error:
            return
        if count != self.import_count:
            self.import_count = count
            self.refresh()

    def notify_sms_import(self):
        from jnius import autoclass

        receiver = autoclass("org.pbc.personalbudgetcontroller.PaymentSmsReceiver")
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        try:
            receiver.notifyImported(activity)
        except Exception:
            self.sms_status = "Payment saved. Notification is unavailable."
            return False
        return True

    def on_pause(self):
        if self.pin_gate.enabled():
            self.lock_app(resume_editor=True)
        return True

    def on_resume(self):
        if platform == "android":
            self.sync_sms()

    def sync_sms(self, *_):
        if self.locked or self.sms_running or not self.sms_opt_in.exists():
            return
        from android.permissions import Permission, check_permission

        if not check_permission(Permission.READ_SMS):
            self.sms_status = "SMS permission is unavailable."
            self.refresh()
            return
        self.sms_running = True
        since = int((datetime.now() - timedelta(days=30)).timestamp() * 1000)

        def scan():
            try:
                rows = read_inbox(since)
                Clock.schedule_once(lambda _: finish(rows))
            except Exception:
                Clock.schedule_once(lambda _: finish(None))

        def finish(rows):
            self.sms_running = False
            if self.locked or not self.sms_opt_in.exists():
                return
            count = 0
            if rows is None:
                self.sms_status = "Could not read SMS."
            else:
                try:
                    count = self.ledger.import_sms(rows)
                    if count:
                        self.import_count = self.ledger.import_count()
                        if self.notify_sms_import():
                            self.sms_status = ("Imported {count} payment alerts.", count)
                    elif not isinstance(self.sms_status, tuple):
                        self.sms_status = "SMS import is on."
                except sqlite3.Error:
                    self.sms_status = "Could not save payment alerts."
            if self.page == "Overview" or (rows and count > 0):
                self.refresh()

        Thread(target=scan, daemon=True).start()

    def show_rows(self, parent, rows, empty):
        if not rows:
            panel = card(parent)
            panel.add_widget(text(empty, color=palette["muted"]))
        for row in rows:
            parent.add_widget(transaction_row(row, lambda row=row: self.transaction_form(row)))

    def show_history(self, content, rows):
        controls = card(content)
        search = input_field(text=self.history_query, hint_text="Search description, category, or date",
                           multiline=False, size_hint_y=None, height=dp(44))
        controls.add_widget(search)
        filters = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
        category = select(text=self.history_category, values=("All categories",) + CATEGORIES)
        direction = select(text=self.history_type, values=("All types", "Income", "Expense"))
        arrange(filters, category, direction)
        controls.add_widget(filters)
        results = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        results.bind(minimum_height=results.setter("height"))
        content.add_widget(results)

        def update(*_):
            self.history_query = search.text
            self.history_category = category.text
            self.history_type = direction.text
            matches = filter_history(rows, search.text, category.text, direction.text)
            results.clear_widgets()
            results.add_widget(text(tr("Transactions ({count})", count=len(matches)), 20))
            self.show_rows(results, matches, "No matching transactions.")

        for field in (search, category, direction):
            field.bind(text=update)
        update()

    def free_money(self, personal_balance):
        today = date.today()
        rows, _, limits = self.ledger.snapshot(today.strftime("%Y-%m"))
        _, expenses = summarize(row for row in rows if row["date"] <= today.isoformat())
        unspent = sum(max(0, limit - expenses.get(category, 0)) for category, limit in limits)
        other_costs = self.prefs.get("outstanding", 0) + self.prefs.get("emergency_gap", 0)
        reserved_goals = sum(goal["reserved"] for goal in self.ledger.goals())
        free = available_money(personal_balance, unspent, other_costs, reserved_goals)
        return free, unspent, other_costs, reserved_goals

    def show_available(self, content, personal_balance):
        free, unspent, other_costs, reserved_goals = self.free_money(personal_balance)
        panel = card(content)
        panel.add_widget(text("Estimated free money", 19))
        panel.add_widget(text(money(free), 26, height=38))
        panel.add_widget(text(f"{tr('Remaining budgets')}  {money(unspent)}", color=palette["muted"]))
        panel.add_widget(text(f"{tr('Other bills and reserve gap')}  {money(other_costs)}", color=palette["muted"]))
        if reserved_goals:
            panel.add_widget(text(f"{tr('Reserved for goals')}  {money(reserved_goals)}", color=palette["muted"]))
        if not self.prefs.get("cash_reviewed"):
            guidance = "Add unpaid bills and the amount still needed for your emergency savings before using this estimate."
        elif free:
            guidance = "Suggestions only. Consider high-interest debt first. For money you won't need soon, research diversified investments, their fees, and their risks."
        else:
            guidance = "Suggestions only. Prioritize bills and emergency savings. Review the estimate when income or expenses change."
        panel.add_widget(text(guidance, 14, color=palette["muted"], height=76, wrap=True))
        panel.add_widget(button("Review bills and reserves", self.reserve_form))

    def show_goals(self, content):
        content.add_widget(button("+ Add goal", self.goal_form))
        goals = self.ledger.goals()
        if not goals:
            card(content).add_widget(text("Plan a purchase or investment goal.", wrap=True, height=40))
        personal, _ = self.ledger.balances(date.today())
        reserved = sum(goal["reserved"] for goal in goals)
        if reserved > max(personal, 0):
            card(content).add_widget(text("Goal reservations exceed your personal balance.",
                                         color=palette["negative"], wrap=True, height=50))
        for goal in goals:
            panel = card(content)
            panel.add_widget(text(goal["title"], 19, bold=True, translate=False))
            panel.add_widget(text(goal["kind"], color=palette["muted"]))
            panel.add_widget(text(tr("{saved} reserved of {target}", saved=money(goal["reserved"]),
                                     target=money(goal["target"])), height=40, wrap=True))
            panel.add_widget(ProgressBar(max=goal["target"], value=goal["reserved"],
                                         size_hint_y=None, height=dp(12)))
            panel.add_widget(text(tr("{amount} left to save", amount=money(goal["target"] - goal["reserved"])),
                                  height=32))
            panel.add_widget(button("Edit goal", lambda goal=goal: self.goal_form(goal)))

    def goal_form(self, goal=None):
        name = input_field(text=goal["title"] if goal else "", multiline=False)
        kind = select(text=goal["kind"] if goal else "Purchase", values=("Purchase", "Investment"))
        target = input_field(text=str(Decimal(goal["target"]).scaleb(-2)) if goal else "", multiline=False)
        reserved = input_field(text=str(Decimal(goal["reserved"]).scaleb(-2)) if goal else "", multiline=False)

        def save_goal():
            value = normalized_amount(reserved.text)
            set_aside = 0 if value in ("", "0", "0.00") else piastres(value)
            self.ledger.save_goal(name.text, kind.text, piastres(normalized_amount(target.text)),
                                  set_aside, goal["id"] if goal else None)

        self.form("Edit goal" if goal else "New goal",
                  [("Goal name", name), ("Goal type", kind), ("Target amount in EGP", target),
                   ("Already set aside in EGP", reserved)], save_goal,
                  (lambda: self.ledger.remove_goal(goal["id"])) if goal else None,
                  delete_title="Delete this goal?", delete_label="Delete goal", keep_label="Keep goal")

    def show_chat(self, content, root):
        intro = card(content)
        intro.add_widget(text("Ask about your ledger", 19, bold=True))
        intro.add_widget(text("Get a brief, or ask about balance, cash flow, expenses, goals, or money available.",
                              14, palette["muted"], 55, wrap=True))
        toolbar = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        period = select(text=self.chat_period, values=PERIODS, size_hint_y=None, height=dp(46))
        period.bind(text=lambda _, value: setattr(self, "chat_period", value))
        arrange(toolbar, period, button("Give me a brief", lambda: submit("Cash flow")))
        intro.add_widget(toolbar)
        for question, response in self.chat_messages:
            prompt = card(content, palette["control"])
            prompt.add_widget(text(question, 15, height=45, wrap=True, translate=False))
            reply = card(content)
            reply.add_widget(text(response, 14, height=130, wrap=True))
        composer = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(7))
        question = input_field(hint_text="Ask about your money", multiline=False)
        send = button("Ask", lambda: submit(question.text))
        send.size_hint_x = None
        send.width = dp(68)
        arrange(composer, question, send)
        root.add_widget(composer)

        def submit(query):
            query = query.strip()[:240]
            if not query:
                return
            labels = {category: (category, tr(category)) for category in CATEGORIES}
            result = answer_question(self.ledger, query, date.today(), self.chat_period, labels)
            self.chat_messages.append((tr(query) if query == "Cash flow" else query, self.chat_answer(result, query)))
            self.chat_messages = self.chat_messages[-16:]
            self.refresh()
            for widget in self.root_box.children:
                if isinstance(widget, ScrollView):
                    widget.scroll_y = 0
                    break

        question.bind(on_text_validate=lambda *_: submit(question.text))

    def chat_answer(self, result, question=""):
        if result.mode == "available":
            query = question.casefold()
            goal = next((goal for goal in self.ledger.goals() if goal["title"].casefold() in query), None)
            if goal:
                free, _, _, _ = self.free_money(result.personal)
                remaining = goal["target"] - goal["reserved"]
                return tr("{goal} needs {remaining} more. Based on this ledger, the gap after estimated free money is {gap}.",
                          goal=goal["title"], remaining=money(remaining), gap=money(max(0, remaining - free)))
            free, _, _, _ = self.free_money(result.personal)
            return tr("Estimated free money: {amount}. Review planned bills and reserves before committing it.",
                      amount=money(free))
        if result.mode == "balance":
            return tr("Personal balance: {amount}.", amount=money(result.personal))
        if result.mode == "held":
            return tr("Held for others: {amount}.", amount=money(result.held))
        if result.mode == "goals":
            goals = self.ledger.goals()
            return tr("Goals: {count}. Reserved: {saved}. Still needed: {left}.", count=len(goals),
                      saved=money(sum(goal["reserved"] for goal in goals)),
                      left=money(sum(goal["target"] - goal["reserved"] for goal in goals)))
        if result.mode == "help":
            return tr("I can answer from your ledger. Try asking for this week's expenses, your balance, or a cash-flow brief.")
        period = tr(result.period)
        if result.mode == "category":
            return tr("{category} spending ({period}): {amount}.",
                      category=tr(result.category), period=period, amount=money(result.category_total))
        if result.mode == "expenses":
            return tr("Expenses ({period}): {amount}.", period=period, amount=money(result.expenses))
        if result.mode == "income":
            return tr("Income ({period}): {amount}.", period=period, amount=money(result.income))
        summary = tr("Cash flow ({period}): income {income}; expenses {expenses}; net {net}.",
                     period=period, income=money(result.income), expenses=money(result.expenses),
                     net=money(result.income - result.expenses))
        if result.top_category:
            summary += " " + tr("Top spending category: {category}.", category=tr(result.top_category))
        return summary

    def reserve_form(self):
        bills = input_field(text=str(Decimal(self.prefs.get("outstanding", 0)).scaleb(-2)), multiline=False)
        reserve = input_field(text=str(Decimal(self.prefs.get("emergency_gap", 0)).scaleb(-2)), multiline=False)

        def amount(value):
            cleaned = value.strip()
            return 0 if cleaned in ("", "0", "0.00") else piastres(normalized_amount(cleaned))

        def save():
            self.update_preferences(outstanding=amount(bills.text), emergency_gap=amount(reserve.text),
                                    cash_reviewed=True)

        self.form("Free money estimates", [
            ("Unpaid bills outside your budgets (EGP)", bills),
            ("Still needed for emergency savings (EGP)", reserve)
        ], save)

    def show_insights(self, content):
        selector = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        for period in PERIODS:
            active = period == self.period
            selector.add_widget(button(
                period, lambda period=period: self.set_period(None, period),
                None if active else palette["surface"], None if active else palette["ink"]
            ))
        content.add_widget(selector)
        first, last = period_bounds(self.anchor, self.period)
        rows = self.ledger.rows_between(first, last)
        income, expenses = summarize(rows)
        spending = sum(expenses.values())
        total = card(content, gradient=True)
        total.add_widget(text("Cash flow", 20, WHITE))
        total.add_widget(text(f"{tr('Income')}  {money(income)}", color=WHITE))
        total.add_widget(text(f"{tr('Expenses')}  {money(spending)}", color=WHITE))
        total.add_widget(text(f"{tr('Net')}  {money(income - spending)}", 24, WHITE, 38))
        chart = card(content)
        chart.add_widget(text("Income and expenses", 18))
        chart.add_widget(text("Green: income   Coral: expenses", 13, color=palette["muted"]))
        buckets = chart_buckets(rows, first, last, self.period)
        if income or spending:
            chart.add_widget(FlowChart(buckets))
            labels = BoxLayout(size_hint_y=None, height=dp(24))
            for index, (label, _, _) in enumerate(buckets):
                labels.add_widget(text(label if len(buckets) < 12 or index % 2 == 0 else "",
                                       10, palette["muted"], 24, align="center"))
            chart.add_widget(labels)
        else:
            chart.add_widget(text("No personal cash flow for this period.", color=palette["muted"]))
        content.add_widget(button("Export this period as CSV", lambda: self.export_report(rows, first, last)))
        if self.export_status:
            content.add_widget(text(self.export_status, color=palette["muted"], height=54, wrap=True))
        if self.period == "Month" and first > date.min:
            previous_start, previous_end = period_bounds(first - timedelta(days=1), "Month")
            previous_rows = self.ledger.rows_between(previous_start, previous_end)
            if previous_rows:
                _, previous_expenses = summarize(previous_rows)
                delta = spending - sum(previous_expenses.values())
                comparison = card(content)
                comparison.add_widget(text("Compared with the previous month", color=palette["muted"]))
                adjustment = "more" if delta > 0 else "less"
                message = tr("{amount} " + adjustment + " spent", amount=money(abs(delta))) if delta else "Spending is unchanged"
                comparison.add_widget(text(message, 18))
        content.add_widget(text("Spending by category", 20, bold=True))
        if expenses:
            breakdown = card(content)
            breakdown.add_widget(SpendingRing(expenses.values()))
            breakdown.add_widget(text(money(spending), 22, height=33, align="center", bold=True))
        if not expenses:
            content.add_widget(text("No personal expenses recorded.", color=palette["muted"]))
        for index, (category, spent) in enumerate(expenses.items()):
            panel = card(content)
            swatch = CHART_COLORS[index % len(CHART_COLORS)]
            category_header = BoxLayout(size_hint_y=None, height=dp(29), spacing=dp(7))
            category_header.add_widget(text("●", 15, swatch, 29, align="center"))
            category_header.children[0].size_hint_x = None
            category_header.children[0].width = dp(18)
            category_header.add_widget(text(f"{tr(category)}  /  {spent / spending:.0%}", 17, bold=True))
            panel.add_widget(category_header)
            panel.add_widget(text(money(spent), color=palette["muted"]))
            panel.add_widget(ProgressBar(max=spending, value=spent, size_hint_y=None, height=dp(12)))
            panel.add_widget(button("View transactions", lambda category=category: self.drill_down(category, (first, last))))

    def drill_down(self, category, bounds):
        self.history_query = ""
        self.history_category = category
        self.history_type = "Expense"
        self.switch("History", history_range=bounds)

    def export_report(self, rows, first, last):
        if self.export_pending:
            return
        filename = f"ledger-{first}-{last}.csv"
        data = transaction_csv(rows)

        def complete(message):
            self.export_pending = False
            self.export_status = message
            self.refresh()

        if platform == "android":
            self.export_pending = True
            save_android(filename, data, lambda message: Clock.schedule_once(lambda _: complete(message)))
        else:
            try:
                path = save_desktop(self.user_data_dir, filename, data)
                complete(tr("CSV saved in {path}", path=path))
            except OSError:
                complete("Could not save CSV.")

    def form(self, title, fields, save, delete=None, add_tools=None, preserve_on_pause=False,
             delete_title="Delete this transaction?", delete_label="Delete transaction",
             keep_label="Keep transaction"):
        layout = BoxLayout(orientation="vertical", padding=(dp(13), dp(10)), spacing=dp(6), size_hint_y=None)
        layout.bind(minimum_height=layout.setter("height"))
        scroller = ScrollView(do_scroll_x=False)
        scroller.add_widget(layout)
        error = text("", 13, color=palette["negative"], height=36, wrap=True)
        popup = self.dialog(title, scroller, size_hint=(.94, None), title_size=dp(19),
                      height=min(Window.height * .92, dp(158 + 72 * len(fields)
                                                          + (50 if delete else 0) + (84 if add_tools else 0))))
        if add_tools:
            add_tools(layout)
        if preserve_on_pause:
            self.active_editor = popup

            def clear_editor(*_):
                if self.active_editor is popup:
                    self.active_editor = None

            popup.bind(on_dismiss=clear_editor)
        for label, field in fields:
            layout.add_widget(text(label, 13, color=palette["muted"], height=20, bold=True))
            field.size_hint_y = None
            field.height = dp(42)
            layout.add_widget(field)
        layout.add_widget(error)

        def submit():
            try:
                save()
            except (ValueError, OSError, sqlite3.Error) as problem:
                message = str(problem) if isinstance(problem, ValueError) else "Could not save."
                show_text(error, message)
                return
            popup.dismiss()
            self.refresh()

        actions = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        actions.add_widget(button("Cancel", popup.dismiss, palette["control"], palette["ink"]))
        actions.add_widget(button("Save", submit))
        layout.add_widget(actions)
        if delete:
            def confirm():
                dialog = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(6))
                warning = self.dialog(delete_title, dialog, size_hint=(.85, None), height=dp(156))

                def remove():
                    delete()
                    warning.dismiss()
                    popup.dismiss()
                    self.refresh()

                dialog.add_widget(button(keep_label, warning.dismiss, palette["control"], palette["ink"]))
                dialog.add_widget(button(delete_label, remove, palette["negative"]))
                warning.open()

            layout.add_widget(button(delete_label, confirm, palette["negative"]))
        popup.open()

    def entry_review_form(self, row):
        comment = input_field(text=row["review_note"], multiline=True)
        status = select(text="Needs review" if row["needs_review"] else "Included",
                        values=("Needs review", "Included"))
        self.form("Review transaction", [("Review status", status), ("Review comment", comment)],
                  lambda: self.ledger.review_entry(row["id"], comment.text, status.text == "Needs review"))

    def transaction_form(self, row=None, direction="Expense"):
        if row:
            direction = "Income" if row["amount"] > 0 else "Expense"
        kind = select(text=direction, values=("Expense", "Income"))
        note = input_field(text=row["note"] if row else "", multiline=False, write_tab=False)
        category = select(text=row["category"] if row else "Other", values=CATEGORIES)
        ownership = select(text="Held for someone else" if row and row["held"] else "Personal",
                            values=("Personal", "Held for someone else"))
        default_date = date.today() if self.month.strftime("%Y-%m") == date.today().strftime("%Y-%m") else self.month
        day = input_field(text=row["date"] if row else default_date.isoformat(), multiline=False, write_tab=False)
        amount = input_field(text=f"{Decimal(abs(row['amount'])).scaleb(-2):.2f}" if row else "",
                           multiline=False, write_tab=False)

        def voice_tools(layout):
            status = text("Android speech services may process audio online.", 12,
                          palette["muted"], height=31, wrap=True)
            listening = False
            language = select(
                text=self.prefs.get("voice_language", VOICE_DEFAULT[self.prefs.get("language", "en")]), values=tuple(LANGUAGES),
                size_hint_y=None, height=dp(44)
            )

            def launch():
                nonlocal listening
                if listening:
                    return
                listening = True
                show_text(status, "Waiting for speech…")

                def heard(transcript, error):
                    def apply(_):
                        nonlocal listening
                        listening = False
                        if error:
                            show_text(status, error)
                            return
                        draft = parse_draft(transcript)
                        note.text = draft.description
                        if draft.kind:
                            kind.text = draft.kind
                        if draft.amount:
                            amount.text = draft.amount
                        if draft.day:
                            day.text = draft.day.isoformat()
                        show_text(status, "Review the draft before saving.")
                    Clock.schedule_once(apply)

                self.update_preferences(voice_language=language.text)
                dictate(language.text, heard)

            controls = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
            language.size_hint_x = .75
            arrange(controls, voice_button(launch), language)
            layout.add_widget(controls)
            layout.add_widget(status)

        def save():
            value = piastres(normalized_amount(amount.text))
            try:
                entered = date.fromisoformat(day.text.strip())
            except ValueError as error:
                raise ValueError("Enter a date as YYYY-MM-DD.") from error
            self.ledger.save(entered.isoformat(), note.text, category.text,
                             value if kind.text == "Income" else -value, row["id"] if row else None,
                             held=ownership.text != "Personal")
            self.month = entered.replace(day=1)

        fields = [("Type", kind), ("Description", note), ("Category", category),
                  ("Date (YYYY-MM-DD)", day), ("Amount in EGP", amount), ("Ownership", ownership)]
        def review_tools(layout):
            def review():
                editor = self.active_editor
                if editor:
                    editor.dismiss()
                self.entry_review_form(row)

            label = "Needs review" if row["needs_review"] else "Flag or comment"
            layout.add_widget(button(label, review, palette["control"], palette["ink"]))
            if row["review_note"]:
                layout.add_widget(text(row["review_note"], 13, palette["muted"], 45,
                                       wrap=True, translate=False))

        self.form("Edit transaction" if row else ("Add money" if direction == "Income" else "Remove money"), fields, save,
                  (lambda: self.ledger.delete(row["id"])) if row else None,
                  add_tools=review_tools if row else (voice_tools if platform == "android" else None),
                  preserve_on_pause=True)

    def budget_form(self):
        category = select(text="Food", values=CATEGORIES)
        amount = input_field(multiline=False, write_tab=False)
        self.form("Monthly category budget", [("Category", category), ("Limit in EGP", amount)],
                  lambda: self.ledger.set_budget(self.month.strftime("%Y-%m"), category.text, piastres(normalized_amount(amount.text))))


if __name__ == "__main__":
    BudgetApp().run()

