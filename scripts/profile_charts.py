"""Render self-contained SVGs for the profile using the daily GitHub data."""

from collections import Counter
from datetime import date

from matplotlib import rc_context
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

BACKGROUND = "#152536"
TEXT = "#f4f8fa"
MUTED = "#b9cad7"
GRID = "#34495a"
TEAL = "#76dec6"
BLUE = "#8fbaff"


def chart(title, subtitle, height):
    figure = Figure(figsize=(10, height), facecolor=BACKGROUND)
    figure.text(0.045, 0.89, title, color=TEXT, fontsize=18, weight="bold")
    figure.text(0.045, 0.79, subtitle, color=MUTED, fontsize=10)
    return figure


def monthly_chart(stats, output):
    end = date.fromisoformat(stats["endedAt"][:10])
    counts = Counter()
    for week in stats["contributionCalendar"]["weeks"]:
        for day in week["contributionDays"]:
            counts[day["date"][:7]] += day["contributionCount"]

    months = []
    for offset in range(11, -1, -1):
        year, month = divmod(end.year * 12 + end.month - 1 - offset, 12)
        months.append(date(year, month + 1, 1))
    values = [counts[month.strftime("%Y-%m")] for month in months]
    period = f"{months[0]:%b %Y} through {end:%d %b %Y}"
    fig = chart("Monthly contributions", f"{period}  ·  GitHub contribution calendar", 3.1)
    ax = fig.add_axes([0.075, 0.15, 0.88, 0.56], facecolor=BACKGROUND)
    x = range(len(months))
    ax.set_xlim(-0.35, len(months) - 0.65)
    ax.set_ylim(0, max(4, max(values) * 1.23))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
    ax.set_xticks(x, [month.strftime("%b") for month in months])
    ax.grid(axis="y", color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)
    ax.tick_params(axis="both", colors=MUTED, length=0, pad=7, labelsize=10)
    ax.spines[:].set_visible(False)
    ax.fill_between(x, values, color=TEAL, alpha=0.12)
    ax.plot(x, values, color=TEAL, linewidth=2.5, marker="o", markersize=5, clip_on=False)
    for i, count in enumerate(values):
        ax.annotate(str(count), (i, count), xytext=(0, 7), textcoords="offset points",
                    ha="center", color=TEXT, fontsize=9)
    description = ", ".join(f"{month:%B %Y}: {n}" for month, n in zip(months, values))
    fig.savefig(output, metadata={"Date": None, "Description": description})


def project_chart(commits, output):
    ranked = sorted(
        ((name, n) for name, n in commits.items() if n > 0),
        key=lambda item: (-item[1], item[0].casefold()),
    )[:5]
    fig = chart("Commits by project", "My all-time commits on the default branch of each leading public project", 3.1)
    if ranked:
        names, counts = zip(*ranked)
        ax = fig.add_axes([0.42, 0.07, 0.52, 0.62], facecolor=BACKGROUND)
        ax.set_xlim(0, max(counts) * 1.17)
        bars = ax.barh(range(len(ranked)), counts, color=BLUE, height=0.58)
        ax.set_yticks(range(len(ranked)), [name if len(name) <= 38 else name[:37] + "…" for name in names])
        ax.invert_yaxis()
        ax.tick_params(axis="y", colors=TEXT, labelsize=10, length=0, pad=8)
        ax.xaxis.set_visible(False)
        ax.spines[:].set_visible(False)
        ax.bar_label(bars, padding=5, color=TEXT, fontsize=10, weight="bold")
    else:
        fig.text(0.045, 0.41, "No attributed commits in public projects yet.", color=MUTED)
    description = ", ".join(f"{name}: {n} commits" for name, n in ranked)
    fig.savefig(output, metadata={"Date": None, "Description": description})


def render_charts(stats, commits, directory):
    directory.mkdir(parents=True, exist_ok=True)
    with rc_context({"font.family": "DejaVu Sans", "svg.fonttype": "none", "svg.hashsalt": "profile-activity"}):
        monthly_chart(stats, directory / "monthly.svg")
        project_chart(commits, directory / "projects.svg")
