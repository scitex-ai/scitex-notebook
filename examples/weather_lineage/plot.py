"""Plot every hourly value as one tile in a year of Tokyo temperatures."""

from calendar import monthrange

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap


def draw(rows, filename):
    plt.switch_backend("Agg")
    assert len(rows) == 365 * 24
    assert rows[0]["time"] == "2023-01-01T00:00"
    assert rows[-1]["time"] == "2023-12-31T23:00"
    values = np.array([float(r["temperature"]) for r in rows]).reshape(365, 24).T
    fig = plt.figure(figsize=(15.6, 5.25), dpi=120, facecolor="#102938")
    ax = fig.add_axes([0.075, 0.145, 0.83, 0.80])
    palette = LinearSegmentedColormap.from_list(
        "air", ["#173150", "#295da0", "#41a9c4", "#ebf2bf", "#ffb35b", "#da534e"]
    )
    im = ax.imshow(
        values,
        origin="lower",
        extent=(0, 365, 0, 24),
        aspect="auto",
        interpolation="nearest",
        cmap=palette,
        vmin=-5,
        vmax=35,
    )
    spans = np.cumsum([0] + [monthrange(2023, m)[1] for m in range(1, 13)])
    for day in spans[1:-1]:
        ax.axvline(day, c="white", alpha=0.24, lw=0.7)
    ax.set_xticks((spans[1:] + spans[:-1]) / 2, [str(i) for i in range(1, 13)])
    ax.set_yticks([0, 6, 12, 18, 24])
    ax.set_ylabel("JST", color="#d6e1e6", fontsize=17, labelpad=9)
    ax.tick_params(colors="#d6e1e6", labelsize=17, length=0, pad=9)
    for spine in ax.spines.values():
        spine.set_visible(False)
    cax = fig.add_axes([0.92, 0.145, 0.015, 0.80])
    scale = fig.colorbar(im, cax=cax, ticks=[-5, 5, 15, 25, 35])
    scale.ax.tick_params(colors="#d6e1e6", labelsize=15, length=0, pad=8)
    scale.set_label("°C", color="#d6e1e6", fontsize=17)
    scale.outline.set_visible(False)
    fig.savefig(filename)
    plt.close(fig)
