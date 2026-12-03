"""Shared Kivy styling and cash-flow chart."""
from decimal import Decimal

from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.widget import Widget

LIGHT = dict(
    ink=(.09, .16, .20, 1), muted=(.32, .41, .45, 1), paper=(.93, .95, .96, 1),
    surface=(1, 1, 1, 1), accent=(.05, .36, .33, 1), negative=(.69, .21, .26, 1),
    control=(.18, .26, .33, 1),
)
DARK = dict(
    ink=(.90, .94, .96, 1), muted=(.67, .75, .80, 1), paper=(.07, .10, .13, 1),
    surface=(.12, .16, .21, 1), accent=(.09, .38, .34, 1), negative=(.97, .53, .55, 1),
    control=(.21, .27, .35, 1),
)
WHITE = (1, 1, 1, 1)
palette = dict(LIGHT)


def theme(dark):
    palette.update(DARK if dark else LIGHT)


def money(value):
    return f"EGP {Decimal(value).scaleb(-2):,.2f}"


def text(value, size=15, color=None, height=28, wrap=False):
    label = Label(text=value, font_size=dp(size), color=color or palette["ink"], halign="left",
                  valign="middle", size_hint_y=None, height=dp(height), shorten=not wrap)
    label.bind(size=lambda widget, size: setattr(widget, "text_size", size))
    return label


def button(value, callback, color=None):
    widget = Button(text=value, font_size=dp(14), background_normal="",
                    background_color=color or palette["accent"], size_hint_y=None, height=dp(46))
    widget.bind(on_release=lambda *_: callback())
    return widget


def card(parent, color=None):
    box = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(14), spacing=dp(4))
    box.bind(minimum_height=box.setter("height"))
    with box.canvas.before:
        Color(*(color or palette["surface"]))
        background = RoundedRectangle(pos=box.pos, size=box.size, radius=[dp(15)])
    box.bind(pos=lambda _, v: setattr(background, "pos", v),
             size=lambda _, v: setattr(background, "size", v))
    parent.add_widget(box)
    return box


class FlowChart(Widget):
    def __init__(self, buckets, **kwargs):
        super().__init__(size_hint_y=None, height=dp(126), **kwargs)
        self.buckets = buckets
        self.bind(pos=self.draw, size=self.draw)
        self.draw()

    def draw(self, *_):
        maximum = max((max(income, expense) for _, income, expense in self.buckets), default=0) or 1
        width = self.width / max(len(self.buckets), 1)
        with self.canvas:
            self.canvas.clear()
            for index, (_, income, expense) in enumerate(self.buckets):
                left = self.x + width * index
                for offset, value, color in (
                    (.10, income, (.12, .64, .51, 1)), (.51, expense, (.89, .36, .43, 1))
                ):
                    if value:
                        Color(*color)
                        RoundedRectangle(pos=(left + offset * width, self.y),
                                         size=(width * .36, self.height * value / maximum),
                                         radius=[dp(3)])
