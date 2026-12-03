from datetime import date, datetime, timedelta
from threading import Thread
from decimal import Decimal
from pathlib import Path
import sqlite3

from kivy.app import App
from kivy.clock import Clock
from kivy.utils import platform
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.progressbar import ProgressBar
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput

from ledger import Ledger, filter_history, piastres, summarize
from sms_import import read_inbox

INK = (.09, .16, .18, 1)
MUTED = (.31, .40, .42, 1)
TEAL = (.07, .36, .32, 1)
PAPER = (.94, .96, .95, 1)
WHITE = (1, 1, 1, 1)
RED = (.65, .19, .19, 1)
CATEGORIES = ("Food", "Transport", "Housing", "Bills", "Health", "Shopping", "Salary", "Other")


def money(value):
    return f"EGP {Decimal(value).scaleb(-2):,.2f}"


def text(value, size=15, color=INK, height=28):
    label = Label(text=value, font_size=dp(size), color=color, halign="left",
                  valign="middle", size_hint_y=None, height=dp(height), shorten=True)
    label.bind(size=lambda widget, size: setattr(widget, "text_size", size))
    return label


def button(value, callback, color=TEAL):
    widget = Button(text=value, font_size=dp(15), background_normal="",
                    background_color=color, size_hint_y=None, height=dp(48))
    widget.bind(on_release=lambda *_: callback())
    return widget


def card(parent, color=WHITE):
    box = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(14), spacing=dp(4))
    box.bind(minimum_height=box.setter("height"))
    with box.canvas.before:
        Color(*color)
        background = RoundedRectangle(pos=box.pos, size=box.size, radius=[dp(14)])
    box.bind(pos=lambda _, v: setattr(background, "pos", v),
             size=lambda _, v: setattr(background, "size", v))
    parent.add_widget(box)
    return box


class BudgetApp(App):
    title = "Personal Budget Controller"

    def build(self):
        Window.clearcolor = PAPER
        Window.softinput_mode = "below_target"
        path = Path(self.user_data_dir)
        path.mkdir(parents=True, exist_ok=True)
        self.ledger = Ledger(path / "ledger.sqlite3")
        self.sms_opt_in = path / "sms-enabled"
        self.sms_running = False
        self.sms_status = ""
        if platform == "android":
            Clock.schedule_interval(self.sync_sms, 30)
            Clock.schedule_once(self.sync_sms, 1)
        self.month = date.today().replace(day=1)
        self.page = "Overview"
        self.history_query = ""
        self.history_category = "All categories"
        self.history_type = "All types"
        self.root_box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(8))
        self.refresh()
        return self.root_box

    def switch(self, page):
        self.page = page
        self.refresh()

    def move_month(self, step):
        number = self.month.year * 12 + self.month.month - 1 + step
        year, month = divmod(number, 12)
        if 1 <= year <= 9999:
            self.month = date(year, month + 1, 1)
        self.refresh()

    def refresh(self):
        root = self.root_box
        root.clear_widgets()
        root.add_widget(text("Personal Budget Controller", 22, height=42))
        months = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        months.add_widget(button("<", lambda: self.move_month(-1)))
        months.add_widget(text(self.month.strftime("%B %Y"), height=48))
        months.add_widget(button(">", lambda: self.move_month(1)))
        root.add_widget(months)
        scroll = ScrollView(do_scroll_x=False)
        content = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10))
        content.bind(minimum_height=content.setter("height"))
        scroll.add_widget(content)
        root.add_widget(scroll)
        rows, balance, limits = self.ledger.snapshot(self.month.strftime("%Y-%m"))
        income, expenses = summarize(rows)
        spending = sum(expenses.values())
        if self.page == "Overview":
            if platform == "android":
                sms_label = "Disable SMS import" if self.sms_opt_in.exists() else "Enable SMS import"
                content.add_widget(button(sms_label, self.toggle_sms))
                if self.sms_status:
                    content.add_widget(text(self.sms_status, color=MUTED))
            summary = card(content, TEAL)
            summary.add_widget(text("Total balance", color=WHITE))
            summary.add_widget(text(money(balance), 32, WHITE, 48))
            totals = card(content)
            totals.add_widget(text("Income this month", color=MUTED))
            totals.add_widget(text(money(income), 21))
            totals.add_widget(text("Spent this month", color=MUTED))
            totals.add_widget(text(money(spending), 21))
            totals.add_widget(text("Net cash flow", color=MUTED))
            totals.add_widget(text(money(income - spending), 21, TEAL if income >= spending else RED))
        if self.page == "Insights":
            self.show_insights(content, income, spending, expenses)
        elif self.page == "Budgets":
            content.add_widget(button("Set category budget", self.budget_form))
            if not limits:
                content.add_widget(text("No budgets for this month.", color=MUTED))
            if limits:
                total_planned = sum(limit for _, limit in limits)
                total_spent = sum(expenses.get(category, 0) for category, _ in limits)
                summary = card(content, TEAL)
                summary.add_widget(text("Budgeted categories", color=WHITE))
                summary.add_widget(text(f"{money(total_spent)} of {money(total_planned)}", 23, WHITE, 40))
            for category, limit_amount in limits:
                spent = expenses.get(category, 0)
                panel = card(content)
                panel.add_widget(text(category, 20))
                panel.add_widget(text(f"{money(spent)} spent of {money(limit_amount)}", color=MUTED))
                panel.add_widget(ProgressBar(max=limit_amount, value=min(spent, limit_amount),
                                             size_hint_y=None, height=dp(12)))
                remaining = limit_amount - spent
                status = "remaining" if remaining >= 0 else "over budget"
                panel.add_widget(text(f"{money(abs(remaining))} {status}", color=TEAL if remaining >= 0 else RED))
        elif self.page == "History":
            self.show_history(content, rows)
            root.add_widget(button("+ Add transaction", self.transaction_form))
        else:
            content.add_widget(text("Recent transactions", 20))
            self.show_rows(content, rows[:5], "No transactions for this month.")
            root.add_widget(button("+ Add transaction", self.transaction_form))
        nav = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        for page in ("Overview", "History", "Budgets", "Insights"):
            nav.add_widget(button(page, lambda page=page: self.switch(page), TEAL if page == self.page else INK))
        root.add_widget(nav)

    def toggle_sms(self):
        if self.sms_opt_in.exists():
            self.sms_opt_in.unlink()
            self.sms_status = "SMS import disabled."
            self.refresh()
            return
        from android.permissions import Permission, request_permissions

        content = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(6))
        message = Label(
            text="Read the last 30 days of SMS to find payment alerts. "
                 "Only recognized transactions are saved on this device.",
            halign="left", valign="middle"
        )
        message.bind(size=lambda widget, size: setattr(widget, "text_size", size))
        content.add_widget(message)
        dialog = Popup(title="Import payment alerts?", content=content, size_hint=(.9, None), height=dp(205))

        def enable():
            dialog.dismiss()
            request_permissions([Permission.READ_SMS], permission_result)

        def permission_result(_, results):
            def finish(_):
                if all(results) and results:
                    self.sms_opt_in.touch()
                    self.sync_sms()
                else:
                    self.sms_status = "Android did not grant SMS access."
                self.refresh()

            Clock.schedule_once(finish)

        content.add_widget(button("Allow SMS import", enable))
        content.add_widget(button("Cancel", dialog.dismiss, INK))
        dialog.open()

    def on_pause(self):
        return True

    def on_resume(self):
        if platform == "android":
            self.sync_sms()

    def sync_sms(self, *_):
        if self.sms_running or not self.sms_opt_in.exists():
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
            if not self.sms_opt_in.exists():
                return
            count = 0
            if rows is None:
                self.sms_status = "Could not read SMS."
            else:
                try:
                    count = self.ledger.import_sms(rows)
                    if count:
                        self.sms_status = f"Imported {count} payment alerts."
                    elif not self.sms_status.startswith("Imported"):
                        self.sms_status = "SMS import is on."
                except sqlite3.Error:
                    self.sms_status = "Could not save payment alerts."
            if self.page == "Overview" or (rows and count > 0):
                self.refresh()

        Thread(target=scan, daemon=True).start()

    def show_rows(self, parent, rows, empty):
        if not rows:
            parent.add_widget(text(empty, color=MUTED))
        for row in rows:
            panel = card(parent)
            panel.add_widget(text(f"{row['date']}  /  {row['category']}", color=MUTED))
            if row["sender"]:
                received = datetime.fromtimestamp(row["received_ms"] / 1000).strftime("%Y-%m-%d %H:%M")
                panel.add_widget(text(f"{row['sender']}  /  {received}", color=MUTED))
            panel.add_widget(button(f"{row['note']}  |  {money(row['amount'])}",
                                    lambda row=row: self.transaction_form(row), INK))

    def show_history(self, content, rows):
        controls = card(content)
        search = TextInput(text=self.history_query, hint_text="Search description, category, or date",
                           multiline=False, size_hint_y=None, height=dp(44))
        controls.add_widget(search)
        filters = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
        category = Spinner(text=self.history_category, values=("All categories",) + CATEGORIES)
        direction = Spinner(text=self.history_type, values=("All types", "Income", "Expense"))
        filters.add_widget(category)
        filters.add_widget(direction)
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
            results.add_widget(text(f"Transactions ({len(matches)})", 20))
            self.show_rows(results, matches, "No matching transactions.")

        for field in (search, category, direction):
            field.bind(text=update)
        update()

    def show_insights(self, content, income, spending, expenses):
        total = card(content, TEAL)
        total.add_widget(text("Monthly cash flow", 20, WHITE))
        total.add_widget(text(f"Income  {money(income)}", color=WHITE))
        total.add_widget(text(f"Expenses  {money(spending)}", color=WHITE))
        total.add_widget(text(f"Net  {money(income - spending)}", 24, WHITE, 38))
        previous = []
        if self.month > date.min:
            previous_month = (self.month - timedelta(days=1)).strftime("%Y-%m")
            previous, _, _ = self.ledger.snapshot(previous_month)
        if previous:
            _, previous_expenses = summarize(previous)
            difference = spending - sum(previous_expenses.values())
            comparison = card(content)
            comparison.add_widget(text("Compared with last month", color=MUTED))
            if difference:
                direction = "more" if difference > 0 else "less"
                comparison.add_widget(text(f"{money(abs(difference))} {direction} spent", 20))
            else:
                comparison.add_widget(text("Spending is unchanged", 20))
        content.add_widget(text("Spending by category", 20))
        if not expenses:
            content.add_widget(text("No expenses recorded this month.", color=MUTED))
        for category, spent in expenses.items():
            panel = card(content)
            panel.add_widget(text(f"{category}  /  {spent / spending:.0%}", 17))
            panel.add_widget(text(money(spent), color=MUTED))
            panel.add_widget(ProgressBar(max=spending, value=spent,
                                         size_hint_y=None, height=dp(12)))
            panel.add_widget(button("View transactions", lambda category=category: self.drill_down(category)))

    def drill_down(self, category):
        self.history_query = ""
        self.history_category = category
        self.history_type = "Expense"
        self.switch("History")

    def form(self, title, fields, save, delete=None):
        layout = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(5))
        error = text("", color=RED, height=32)
        popup = Popup(title=title, content=layout, size_hint=(.94, None),
                      height=dp(154 + 67 * len(fields) + (50 if delete else 0)))
        for label, field in fields:
            layout.add_widget(text(label, color=WHITE, height=20))
            field.size_hint_y = None
            field.height = dp(42)
            layout.add_widget(field)
        layout.add_widget(error)

        def submit():
            try:
                save()
            except (ValueError, sqlite3.Error) as problem:
                error.text = str(problem) if isinstance(problem, ValueError) else "Could not save."
                return
            popup.dismiss()
            self.refresh()

        actions = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        actions.add_widget(button("Cancel", popup.dismiss, INK))
        actions.add_widget(button("Save", submit))
        layout.add_widget(actions)
        if delete:
            def confirm():
                dialog = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(6))
                warning = Popup(title="Delete this transaction?", content=dialog, size_hint=(.85, None), height=dp(156))

                def remove():
                    delete()
                    warning.dismiss()
                    popup.dismiss()
                    self.refresh()

                dialog.add_widget(button("Keep transaction", warning.dismiss, INK))
                dialog.add_widget(button("Delete transaction", remove, RED))
                warning.open()

            layout.add_widget(button("Delete transaction", confirm, RED))
        popup.open()

    def transaction_form(self, row=None):
        kind = Spinner(text="Income" if row and row["amount"] > 0 else "Expense", values=("Expense", "Income"))
        note = TextInput(text=row["note"] if row else "", multiline=False, write_tab=False)
        category = Spinner(text=row["category"] if row else "Other", values=CATEGORIES)
        default_date = date.today() if self.month.strftime("%Y-%m") == date.today().strftime("%Y-%m") else self.month
        day = TextInput(text=row["date"] if row else default_date.isoformat(), multiline=False, write_tab=False)
        amount = TextInput(text=f"{Decimal(abs(row['amount'])).scaleb(-2):.2f}" if row else "",
                           multiline=False, write_tab=False)

        def save():
            value = piastres(amount.text)
            self.ledger.save(day.text, note.text, category.text,
                             value if kind.text == "Income" else -value, row["id"] if row else None)
            self.month = date.fromisoformat(day.text.strip()).replace(day=1)

        fields = [("Type", kind), ("Description", note), ("Category", category),
                  ("Date (YYYY-MM-DD)", day), ("Amount in EGP", amount)]
        self.form("Edit transaction" if row else "New transaction", fields, save,
                  (lambda: self.ledger.delete(row["id"])) if row else None)

    def budget_form(self):
        category = Spinner(text="Food", values=CATEGORIES)
        amount = TextInput(multiline=False, write_tab=False)
        self.form("Monthly category budget", [("Category", category), ("Limit in EGP", amount)],
                  lambda: self.ledger.set_budget(self.month.strftime("%Y-%m"), category.text, piastres(amount.text)))


if __name__ == "__main__":
    BudgetApp().run()

