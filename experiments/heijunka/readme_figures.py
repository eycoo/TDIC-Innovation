"""Render the README plots offline from the frozen paired study."""
import json
from pathlib import Path

import matplotlib as mpl
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
import numpy as np


ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'results' / 'paired'
OUTPUT = ROOT.parents[1] / 'image' / 'heijunka'
BLUE, RUST, INK, GRID = '#005580', '#a84400', '#252525', '#d5d5d5'
LABELS = {
    'HEIJUNKA+': 'HEIJUNKA+', 'hybrid_long': 'Long hybrid', '---': 'Greedy',
    'old_hybrid': 'Original hybrid', 'old_no_anneal': 'No annealing',
    'old_short_memory': 'Short memory', 'old_adaptive': 'Adaptive selector',
    'old_tabu': 'Tabu search', 'old_SA': 'Simulated annealing', 'old_GA': 'Genetic search',
    'RLsto': 'Local RLsto', 'RLsto_sample': 'Sampled RLsto', 'old_PPO': 'Linear PPO',
    'old_random': 'Random order', 'old_block': 'Model blocks',
}


def canvas(height, left, bottom, right, top):
    # Size in points; STIXGeneral ships with Matplotlib and has Times-like metrics.
    fig = Figure(figsize=(504 / 72, height / 72), dpi=288, facecolor='white')
    FigureCanvasAgg(fig)
    return fig.add_axes((left / 504, bottom / height, (right-left) / 504, (top-bottom) / height))


def save(ax, name):
    ax.figure.savefig(OUTPUT / name, transparent=False)
    ax.figure.clear()


def table_axis(ax, rows, limits, ticks):
    ax.set(ylim=(rows - .5, -.5), xlim=limits, xticks=ticks, yticks=[])
    ax.grid(axis='x', color=GRID, lw=.5)
    ax.spines['left'].set_visible(False)
    columns = mpl.transforms.blended_transform_factory(ax.figure.transFigure, ax.transData)
    ax.plot([.024, .976], [-.5, -.5], transform=columns, color=INK, lw=.65, clip_on=False)
    return columns


def cell(ax, x, row, text, color=INK, bold=False, align='center'):
    # Columns use figure points so headers align with data regardless of the x scale.
    ax.annotate(text, (x, row), xycoords=('figure points', 'data'), annotation_clip=False,
                va='center', ha=align, color=color, weight='bold' if bold else 'normal')


def benchmark():
    scores = json.loads((DATA / 'summary.json').read_text(encoding='utf8'))['public']['by_method']
    methods = sorted(scores, key=lambda key: scores[key]['all']['events'])
    ax = canvas(322, 128, 24, 390, 294)
    columns = table_axis(ax, len(methods), (37, 193), range(40, 191, 30))
    cell(ax, 12, -1.26, 'Local method', bold=True, align='left')
    cell(ax, 259, -1.26, 'Mean handoffs per schedule', bold=True)
    for row, key in enumerate(methods):
        cell(ax, 12, row, LABELS[key], align='left')
        pair = scores[key]['all']
        ax.plot([pair['open_events'], pair['events']], [row + .1, row - .1], lw=1.1, color='#707070')

    for metric, label, x, shift, marker, color, fill in [
        ('events', 'Return', 421, -.1, 'o', BLUE, BLUE),
        ('open_events', 'Open', 475, .1, '^', RUST, 'white'),
    ]:
        means = [scores[k]['all'][metric] for k in methods]
        ax.plot(means, np.arange(len(methods)) + shift, marker, color=color, mfc=fill, ms=4.35, mew=1)
        cell(ax, x + 5, -1.26, label, color, True)
        ax.plot((x - 19) / 504, -1.26, marker, color=color, mfc=fill, ms=5.4, mew=1.1,
                transform=columns, clip_on=False)
        best = min(means)
        for row, value in enumerate(means):
            cell(ax, x, row, f'{value:.2f}', color, value == best)
    save(ax, 'benchmark.png')


def failures():
    with np.load(DATA / 'fresh.npz') as archive:
        lengths, ids = archive['lengths'], archive['ids']
        methods = archive['methods'].tolist()
        values = archive['values'][:, :, archive['metrics'].tolist().index('events')]
        delta = values[:, methods.index('HEIJUNKA+')] - values[:, methods.index('hybrid_long')]

    levels = np.unique(lengths)
    ax = canvas(299, 62, 43, 407, 271)
    table_axis(ax, len(levels), (-20, 7.5), range(-18, 7, 3))
    ax.set_xlabel('HEIJUNKA+ minus long hybrid (handoffs per schedule)', labelpad=5)
    ax.axvline(0, color=INK, lw=1)
    for x, title, ink in [(32, 'Vehicles', INK), (180, 'Fewer handoffs', BLUE),
                          (360, 'More handoffs', RUST), (431, 'Wins', BLUE), (475, 'Losses', RUST)]:
        cell(ax, x, -.87, title, ink, True)
    for row, length in enumerate(levels):
        d = delta[lengths == length]
        # Preserve exact differences; offset only the categorical axis in archive order.
        y = row + np.linspace(-.36, .36, len(d))
        wins, losses = d < 0, d > 0
        ax.scatter(d[wins], y[wins], s=8, color=BLUE, alpha=.68, linewidths=0)
        ax.scatter(d[losses], y[losses], s=16, color=RUST, marker='D', linewidths=0)
        cell(ax, 32, row, str(length))
        cell(ax, 431, row, str(wins.sum()), BLUE)
        cell(ax, 475, row, str(losses.sum()), RUST, losses.any())
        if d.max() == delta.max():
            worst = d.argmax()
            case = ids[lengths == length][worst]
            ax.annotate(f'Order {case}\n{d[worst]:+.2f}', (d[worst], y[worst]), (4.4, row - 1),
                        ha='center', va='center', color=RUST,
                        arrowprops={'arrowstyle': '-', 'color': RUST, 'lw': .8, 'shrinkB': 4})
    save(ax, 'failures.png')


def training_curve():
    history = np.genfromtxt(DATA / 'training_curve.tsv', delimiter='\t', names=True)
    actions = history['actions_per_layout'] / 1e6
    cost = history['mean_cost_per_action']
    ax = canvas(224, 45, 42, 485, 208)
    ax.set(xlim=(0, 50), ylim=(0, 6.3), xticks=range(0, 51, 5), yticks=range(7),
           xlabel='Training actions per policy (millions)', ylabel='Cumulative mean cost per action')
    ax.grid(axis='y', lw=.5, color=GRID)
    ax.plot(actions, cost, lw=1.8, color=BLUE)
    for i, note, offset, align in [(0, 'First', (9, -6), 'left'),
                                   (cost.argmin(), 'Minimum', (0, 14), 'center'),
                                   (-1, 'Final', (-3, 12), 'right')]:
        ax.plot(actions[i], cost[i], 'o', color=BLUE, ms=5, clip_on=False)
        ax.annotate(f'{note}  {cost[i]:.4f}', (actions[i], cost[i]), offset, textcoords='offset points',
                    ha=align, color=BLUE, weight='bold')
    ax.text(21, 5.38, 'Local RLsto training cost', weight='bold')
    ax.text(21, 4.45, 'Valid action: number of overloaded stations')
    ax.text(21, 3.45, 'Invalid action: 10 penalty points')
    save(ax, 'training-curve.png')


if __name__ == '__main__':
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with mpl.rc_context({'font.family': 'STIXGeneral', 'font.size': 11.5, 'axes.labelsize': 12,
                         'text.color': INK, 'axes.labelcolor': INK, 'axes.edgecolor': INK,
                         'xtick.color': INK, 'ytick.color': INK, 'axes.axisbelow': True,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.linewidth': .65, 'xtick.major.size': 2.5, 'ytick.major.size': 2.5}):
        benchmark()
        failures()
        training_curve()
