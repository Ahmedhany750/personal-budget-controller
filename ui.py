"""Visual primitives shared by dashboard, reports, and editor screens."""
from decimal import Decimal

from kivy.graphics import Color, Line, RoundedRectangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.properties import StringProperty
from kivy.uix.dropdown import DropDown
from locale_ui import display, rtl, translate as tr
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

LIGHT = dict(
    ink=(.09, .16, .20, 1), muted=(.34, .41, .45, 1), paper=(.94, .95, .93, 1),
    surface=(1, 1, .99, 1), accent=(.09, .31, .28, 1), negative=(.67, .23, .30, 1),
    control=(.88, .92, .88, 1), primary=(.80, .90, .59, 1), positive=(.09, .38, .30, 1),
    grid=(.88, .90, .88, 1), hero_base=(.08, .22, .21, 1), hero_end=(.18, .37, .31, 1),
)
DARK = dict(
    ink=(.94, .96, .94, 1), muted=(.67, .73, .72, 1), paper=(.07, .10, .11, 1),
    surface=(.12, .16, .17, 1), accent=(.18, .40, .34, 1), negative=(1, .57, .62, 1),
    control=(.18, .24, .25, 1), primary=(.80, .90, .59, 1), positive=(.68, .87, .64, 1),
    grid=(.22, .28, .29, 1), hero_base=(.11, .23, .29, 1), hero_end=(.16, .36, .32, 1),
)
WHITE = (1, 1, 1, 1)
DARK_INK = (.10, .18, .14, 1)
palette = dict(LIGHT)
CHART_COLORS = ((.29, .70, .57, 1), (.91, .52, .47, 1), (.60, .58, .87, 1),
                (.81, .65, .35, 1), (.42, .65, .82, 1), (.58, .72, .35, 1))
ICONS = {
    "Overview": (((2, 3), (2, 9), (8, 14), (14, 9), (14, 3), (13, 2), (3, 2), (2, 3)),
                 ((6, 2), (6, 6), (7, 7), (9, 7), (10, 6), (10, 2))),
    "History": (((3, 2), (3, 14), (13, 14), (13, 2), (11, 3), (9, 2), (7, 3), (5, 2), (3, 2)),
                ((6, 10), (10, 10)), ((6, 7), (10, 7))),
    "language": (((8, 14), (11.5, 13), (14, 9), (14, 7), (11.5, 3), (8, 2), (4.5, 3), (2, 7),
                  (2, 9), (4.5, 13), (8, 14)), ((2, 8), (14, 8)),
                 ((8, 14), (5.5, 11), (5, 8), (5.5, 5), (8, 2)),
                 ((8, 14), (10.5, 11), (11, 8), (10.5, 5), (8, 2))),
    "Budgets": (((2, 4), (2, 12), (3, 13), (12, 13), (13, 12), (13, 10), (14, 9), (14, 4),
                 (13, 3), (3, 3), (2, 4)), ((2, 10), (13, 10)),
                ((14, 8), (11, 8), (10, 7), (11, 6), (14, 6))),
    "Insights": (((2, 14), (2, 3), (3, 2), (14, 2)), ((5, 5), (5, 9)), ((8, 5), (8, 13)),
                 ((11, 5), (11, 10)), ((14, 5), (14, 8))),
    "income": (((8, 13), (8, 4)), ((4, 8), (8, 4), (12, 8))),
    "expense": (((8, 3), (8, 12)), ((4, 8), (8, 12), (12, 8))),
    "voice": (((6, 7), (6, 12), (8, 14), (10, 12), (10, 7), (8, 5), (6, 7)),
              ((3, 8), (3, 6), (6, 3), (10, 3), (13, 6), (13, 8)), ((8, 3), (8, 1))),
    "held": (((3, 8), (3, 3), (13, 3), (13, 8), (3, 8)), ((5, 8), (5, 11), (8, 14), (11, 11), (11, 8))),
}


def theme(dark):
    palette.update(DARK if dark else LIGHT)


def money(value):
    number = f"{Decimal(value).scaleb(-2):,.2f}"
    if rtl():
        return f"{number} جنيه"
    if tr("Month") == "Mois":
        return number.replace(",", "\u202f").replace(".", ",") + " EGP"
    return f"EGP {number}"


def show_text(label, value, translate=True):
    rendered, font = display(tr(value) if translate else value)
    label.font_name = font or "Roboto"
    label.text = rendered


def text(value, size=15, color=None, height=28, wrap=False, bold=False, align=None, translate=True):
    label = Label(font_size=dp(size), color=color or palette["ink"], halign=align or ("right" if rtl() else "left"),
                  valign="middle", size_hint_y=None, height=dp(height), shorten=not wrap, bold=bold)
    label.bind(size=lambda widget, size: setattr(widget, "text_size", size))
    show_text(label, value, translate)
    return label


def surface(widget, color, radius=18, texture=None):
    with widget.canvas.before:
        shade = Color(*color)
        background = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[dp(radius)], texture=texture)
    widget.bind(pos=lambda _, v: setattr(background, "pos", v),
                size=lambda _, v: setattr(background, "size", v))
    return shade


class Action(ButtonBehavior, BoxLayout):
    pass


def button(value, callback, color=None, foreground=None):
    widget = Action(size_hint_y=None, height=dp(46))
    base = color or palette["primary"]
    shade = surface(widget, base, 14)
    widget.add_widget(text(value, 14, foreground or (DARK_INK if color is None else WHITE),
                           46, bold=True, align="center"))
    widget.bind(on_release=lambda *_: callback(),
                state=lambda _, state: setattr(shade, "rgba", (*base[:3], .72 if state == "down" else base[3])))
    return widget


def card(parent, color=None, gradient=False):
    box = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(16), spacing=dp(4))
    box.bind(minimum_height=box.setter("height"))
    if gradient:
        texture = Texture.create(size=(32, 1), colorfmt="rgb")
        a, b = palette["hero_base"], palette["hero_end"]
        texture.blit_buffer(bytes(round(255 * (x + (y - x) * step / 31))
                                  for step in range(32) for x, y in zip(a[:3], b[:3])),
                            colorfmt="rgb", bufferfmt="ubyte")
        surface(box, WHITE, 22, texture)
    else:
        surface(box, color or palette["surface"])
    parent.add_widget(box)
    return box


class Icon(Widget):
    def __init__(self, name, color, **kwargs):
        super().__init__(**kwargs)
        self.name = name
        self.color = color
        self.bind(pos=self.draw, size=self.draw)
        self.draw()

    def draw(self, *_):
        scale = dp(18) / 16
        x = self.center_x - 8 * scale
        y = self.center_y - 8 * scale
        with self.canvas:
            self.canvas.clear()
            Color(*self.color)
            for stroke in ICONS[self.name]:
                points = [value for px, py in stroke for value in (x + px * scale, y + py * scale)]
                Line(points=points, width=dp(1.15), cap="round", joint="round")


def input_field(**kwargs):
    if "hint_text" in kwargs:
        kwargs["hint_text"], hint_font = display(tr(kwargs["hint_text"]))
    else:
        hint_font = None
    field = TextInput(
        background_normal="", background_active="", background_color=(0, 0, 0, 0),
        foreground_color=palette["ink"], hint_text_color=palette["muted"],
        cursor_color=palette["positive"], padding=(dp(12), dp(11)),
        font_size=dp(15), **kwargs
    )
    def input_font(_, value):
        _, font = display(value)
        field.font_name = font or hint_font or "Roboto"

    field.bind(text=input_font)
    input_font(field, field.text)
    if rtl():
        field.halign = "right"
    shade = surface(field, palette["control"], 12)
    field.bind(focus=lambda _, active: setattr(shade, "rgba", palette["surface"] if active else palette["control"]))
    return field


class Select(Action):
    text = StringProperty("")

    def __init__(self, value, values, **kwargs):
        super().__init__(**kwargs)
        self.text = value
        surface(self, palette["control"], 12)
        self.label = text(value, 14, height=44, align="center")
        self.add_widget(self.label)
        self.bind(text=lambda _, value: show_text(self.label, value))
        self.dropdown = DropDown()
        for value in values:
            self.dropdown.add_widget(button(value, lambda value=value: self.dropdown.select(value),
                                            palette["surface"], palette["ink"]))
        self.dropdown.bind(on_select=lambda _, value: setattr(self, "text", value))
        self.bind(on_release=lambda *_: self.dropdown.open(self))


def select(text, values, **kwargs):
    return Select(text, values, **kwargs)


def language_button(callback):
    widget = Action(size_hint_x=None, width=dp(44), size_hint_y=None, height=dp(46))
    surface(widget, palette["control"], 12)
    widget.add_widget(Icon("language", palette["ink"]))
    widget.bind(on_release=lambda *_: callback())
    return widget


def arrange(container, *widgets):
    for widget in reversed(widgets) if rtl() else widgets:
        container.add_widget(widget)


def voice_button(callback):
    widget = Action(size_hint_y=None, height=dp(46), padding=(dp(10), 0), spacing=dp(8))
    surface(widget, palette["control"], 12)
    widget.add_widget(Icon("voice", palette["ink"], size_hint_x=None, width=dp(22)))
    widget.add_widget(text("Speak transaction", 14, height=46, bold=True))
    widget.bind(on_release=lambda *_: callback())
    return widget


def navigation(pages, current, on_page):
    bar = BoxLayout(size_hint_y=None, height=dp(61), padding=dp(4), spacing=dp(4))
    surface(bar, palette["surface"], 19)
    for page in reversed(pages) if rtl() else pages:
        tab = Action(orientation="vertical", padding=(0, dp(4)))
        active = page == current
        color = DARK_INK if active else palette["muted"]
        if active:
            surface(tab, palette["primary"], 14)
        tab.add_widget(Icon(page, color))
        tab.add_widget(text(page, 11, color, 17, bold=active, align="center"))
        tab.bind(on_release=lambda _, page=page: on_page(page))
        bar.add_widget(tab)
    return bar


def transaction_row(row, callback):
    color = palette["positive"] if row["amount"] > 0 else palette["negative"]
    status = "held" if row["held"] else "income" if row["amount"] > 0 else "expense"
    line = Action(size_hint_y=None, height=dp(66), padding=(dp(10), dp(7)), spacing=dp(10))
    surface(line, palette["surface"], 14)
    badge = BoxLayout(size_hint_x=None, width=dp(36), padding=(0, dp(7)))
    icon = Icon(status, palette["ink"])
    surface(icon, palette["control"], 10)
    badge.add_widget(icon)
    names = BoxLayout(orientation="vertical")
    names.add_widget(text(row["note"], 15, height=25, bold=True, translate=False))
    detail = tr("Held for others" if row["held"] else row["category"])
    if row["needs_review"]:
        detail = tr("Needs review")
    stamp = row["date"][5:]
    if row["sender"]:
        from datetime import datetime
        stamp = datetime.fromtimestamp(row["received_ms"] / 1000).strftime("%m-%d %H:%M")
        detail = f"{row['sender']} · {detail}"
    names.add_widget(text(f"{detail} · {stamp}", 11, palette["muted"], 20))
    amount = text(money(row["amount"]), 13, color, 50, align="right", bold=True)
    amount.size_hint_x = .82
    arrange(line, badge, names, amount)
    line.bind(on_release=lambda *_: callback())
    return line


class FlowChart(Widget):
    def __init__(self, buckets, height=126, **kwargs):
        super().__init__(size_hint_y=None, height=dp(height), **kwargs)
        self.buckets = buckets
        self.bind(pos=self.draw, size=self.draw)
        self.draw()

    def draw(self, *_):
        maximum = max((max(income, expense) for _, income, expense in self.buckets), default=0) or 1
        width = self.width / max(len(self.buckets), 1)
        with self.canvas:
            self.canvas.clear()
            Color(*palette["grid"])
            for portion in (0, .33, .66, 1):
                y = self.y + self.height * portion
                Line(points=(self.x, y, self.right, y), width=dp(.6))
            for index, (_, income, expense) in enumerate(self.buckets):
                left = self.x + width * index
                for offset, value, color in ((.14, income, CHART_COLORS[0]), (.52, expense, CHART_COLORS[1])):
                    if value:
                        Color(*color)
                        RoundedRectangle(pos=(left + offset * width, self.y),
                                         size=(width * .28, self.height * value / maximum),
                                         radius=[dp(4)])


class SpendingRing(Widget):
    def __init__(self, values, **kwargs):
        super().__init__(size_hint_y=None, height=dp(110), **kwargs)
        self.values = list(values)
        self.bind(pos=self.draw, size=self.draw)
        self.draw()

    def draw(self, *_):
        radius = max(dp(12), min(self.width, self.height) / 2 - dp(12))
        start = 0
        total = sum(self.values)
        with self.canvas:
            self.canvas.clear()
            Color(*palette["grid"])
            Line(circle=(self.center_x, self.center_y, radius), width=dp(5))
            for i, value in enumerate(self.values):
                arc = 360 * value / total
                Color(*CHART_COLORS[i % len(CHART_COLORS)])
                gap = min(2, arc / 4)
                Line(circle=(self.center_x, self.center_y, radius, start + gap, start + arc - gap),
                     width=dp(5), cap="round")
                start += arc
