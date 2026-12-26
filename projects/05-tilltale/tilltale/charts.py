"""Draws the charts with Matplotlib and returns each one as SVG text."""

import io
import warnings

import matplotlib as mpl
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.axis import Axis
from matplotlib.figure import Figure
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, MaxNLocator

from tilltale.wording import format_money

BLUE, LIGHT_BLUE = "#257de0", "#9dc8f7"
INK, GREY, GRID = "#191919", "#666666", "#e4e4e4"
MAX_LABELS = 12
MAX_NAME = 30

STYLE = {
    "font.size": 10,
    "text.color": INK,
    "text.parse_math": False,  # otherwise "$5 cup, $3 lid" is read as a formula
    "axes.edgecolor": GRID,
    "axes.axisbelow": True,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.spines.left": False,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "xtick.color": GREY,
    "ytick.color": GREY,
    "xtick.major.size": 0,
    "ytick.major.size": 0,
    "svg.fonttype": "none",  # real text, so the browser can show letters of any language
    "svg.hashsalt": "tilltale",  # the same data always gives the same file
}
PERIOD_LABELS = {"week": "%d %b", "month": "%b\n%Y", "year": "%Y"}


def trend_chart(trend: pd.DataFrame, period: str, currency: str) -> str:
    with mpl.rc_context(STYLE):
        figure, axes = _new_chart(height=3.2)
        positions = range(len(trend))
        colors = [BLUE if complete else LIGHT_BLUE for complete in trend["complete"]]
        axes.bar(positions, trend["cents"], color=colors, width=min(0.7, len(trend) * 0.08))
        step = -(-len(trend) // MAX_LABELS)  # rounds up
        starts = trend.index.start_time[::step]
        axes.set_xticks(positions[::step], [f"{day:{PERIOD_LABELS[period]}}" for day in starts])
        axes.set_xlim(-0.6, len(trend) - 0.4)
        _money_axis(axes.yaxis, currency, trend["cents"])
        if not trend["complete"].all():
            axes.legend(
                handles=[
                    Patch(color=BLUE, label=f"Full {period}"),
                    Patch(color=LIGHT_BLUE, label=f"The file covers only part of this {period}"),
                ],
                loc="lower left",
                bbox_to_anchor=(0, 1),
                ncols=2,
                frameon=False,
            )
        return _to_svg(figure)


def product_chart(products: pd.DataFrame, currency: str) -> str:
    with mpl.rc_context(STYLE):
        figure, axes = _new_chart(height=0.6 + 0.32 * len(products))
        bars = axes.barh(range(len(products)), products["cents"], color=BLUE, height=0.62)
        labels = _money_labels(products["cents"], currency)
        axes.bar_label(bars, labels, padding=4, color=INK)
        axes.set_yticks(range(len(products)), [_shorten(name) for name in products.index])
        axes.tick_params(axis="y", labelcolor=INK)
        axes.invert_yaxis()  # best product at the top
        axes.margins(x=0.12)
        _money_axis(axes.xaxis, currency, products["cents"])
        return _to_svg(figure)


def weekday_chart(weekdays: pd.Series, currency: str) -> str:
    with mpl.rc_context(STYLE):
        figure, axes = _new_chart(height=2.8)
        bars = axes.bar(range(7), weekdays, color=BLUE, width=0.45)
        labels = _money_labels(weekdays, currency)
        axes.bar_label(bars, labels, padding=3, color=INK)
        axes.set_xticks(range(7), weekdays.index)
        axes.margins(y=0.12)
        _money_axis(axes.yaxis, currency, weekdays)
        return _to_svg(figure)


def _new_chart(height: float) -> tuple[Figure, Axes]:
    # Figure instead of pyplot: no window, and nothing stays in memory afterwards.
    figure = Figure(figsize=(8, height), layout="constrained")
    return figure, figure.subplots()


def _money_labels(values: pd.Series, currency: str) -> list[str]:
    return [format_money(cents, currency, _decimals(values)) for cents in values]


def _decimals(values: pd.Series) -> int:
    """Whole amounts are easier to read, but for a few dollars the cents matter."""
    return 2 if values.abs().max() < 2000 else 0


def _money_axis(axis: Axis, currency: str, values: pd.Series) -> None:
    decimals = _decimals(values)
    axis.set_major_locator(MaxNLocator(5))
    axis.set_major_formatter(
        FuncFormatter(lambda cents, _: format_money(cents, currency, decimals))
    )
    axis.grid(True)


def _shorten(name: str) -> str:
    return name if len(name) <= MAX_NAME else f"{name[: MAX_NAME - 1].rstrip()}…"


def _to_svg(figure: Figure) -> str:
    file = io.StringIO()
    with warnings.catch_warnings():
        # Matplotlib's own font lacks some alphabets. The browser's fonts draw the text.
        warnings.filterwarnings("ignore", message="Glyph .* missing from font")
        figure.savefig(file, format="svg", metadata={"Date": None})
    return file.getvalue()
