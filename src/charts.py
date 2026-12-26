"""One chart style for the whole project."""
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

BLUE, ORANGE, GREY = "#257de0", "#f47230", "#c2c2c2"
STATUS = {"Healthy": "#c2c2c2", "Watch": "#fbb315", "Needs action": "#dc3c3d"}
INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"


def use_style():
    plt.rcParams.update({
        "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
        "text.parse_math": False, "figure.dpi": 110, "savefig.dpi": 160, "savefig.bbox": "tight",
        "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 10.5, "text.color": INK,
        "axes.edgecolor": GREY, "axes.labelcolor": MUTED, "axes.spines.top": False,
        "axes.spines.right": False, "axes.spines.left": False, "axes.grid": True, "axes.axisbelow": True,
        "grid.color": GRID, "grid.linewidth": 0.8, "xtick.color": MUTED, "ytick.color": MUTED,
        "xtick.major.size": 0, "ytick.major.size": 0, "legend.frameon": False,
        "lines.linewidth": 2, "lines.solid_capstyle": "round",
    })


def titles(ax, title, subtitle):
    """Finding in bold, then what is plotted."""
    ax.set_title(title, loc="left", fontsize=13, fontweight="bold", pad=26)
    ax.text(0, 1.03, subtitle, transform=ax.transAxes, color=MUTED, fontsize=10, va="bottom")


def money(value, _=None):
    if abs(value) >= 1e6:
        return f"R${value / 1e6:.2f}M"
    return f"R${value / 1e3:.0f}K" if value else "0"


def percent(value, _=None):
    return f"{value:g}%"


money_axis, percent_axis = FuncFormatter(money), FuncFormatter(percent)
