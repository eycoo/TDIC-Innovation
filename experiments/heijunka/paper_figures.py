"""Printable vector figures. Dimensions are in PDF points at final placement."""
from pathlib import Path

import matplotlib as mpl
from matplotlib import colors, font_manager
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle
import numpy as np

BLUE, RUST = '#005580', '#bf5100'
EDGE, GRID = '#303030', '#d5d5d5'
AQUA, GOLD, MINT, ROSE = '#c5eafa', '#fff8bb', '#cdfaca', '#f6d8f0'


def canvas(w, h):
    fig = Figure(figsize=(w / 72, h / 72), dpi=144, facecolor='white')
    FigureCanvasAgg(fig)
    return fig


def save(fig, directory, name, title):
    fig.savefig(directory / (name + '.pdf'), metadata={'Title': title, 'CreationDate': None})
    fig.savefig(directory / (name + '.png'), dpi=360)
    fig.clear()


def pipeline(folder, strips):
    fig = canvas(486, 145)
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 486), ylim=(145, 0))
    ax.set_axis_off()
    font_manager.findfont('Times New Roman', fallback_to_default=False)

    def text(x, y, label, size=6.6, bold=False, rot=0, italic=False):
        ax.text(x, y, label, ha='center', va='center', family='Times New Roman', size=size,
                weight='bold' if bold else 'normal', style='italic' if italic else 'normal',
                rotation=rot, linespacing=1.04, zorder=5)

    def box(x, y, w, h, fill='white', copies=1):
        for i in reversed(range(copies)):
            ax.add_patch(FancyBboxPatch((x+i*1.3, y+i*1.3), w, h, boxstyle='round,pad=0,rounding_size=3.3',
                                        facecolor=fill, edgecolor=EDGE, lw=.38, zorder=3))

    def path(start, end, *bends):
        pts = (start, end, *bends)
        if bends:
            ax.plot(*zip(*pts[:-1]), color=EDGE, lw=.48, zorder=2, solid_capstyle='butt')
        ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle='-|>',
                                     shrinkA=0, shrinkB=0, lw=.48, mutation_scale=4.5, color=EDGE, zorder=2))

    def strip(x, y, items):
        for i, item in enumerate(items):
            xx = x + 8.1 * (i % 5)
            yy = y + 8.7 * (i // 5)
            ax.add_patch(Rectangle((xx, yy), 7.8, 8.4, fc=[AQUA, GOLD, MINT, ROSE][int(item) % 4],
                                   ec='white', lw=.22, zorder=4))
            text(xx + 3.9, yy + 4.2, str(item), 6.1, True)

    for x, right, label, edge, face in [
            (1, 91, 'Order and line', '#a3a3a3', '#f8f8f8'),
            (95, 211, 'Station model', '#7373ff', '#f1f1ff'),
            (215, 342, 'Sequence search', '#3cb543', '#f2fff2'),
            (346, 485, 'Paired evaluation', '#be6cbb', '#faf2fa')]:
        ax.add_patch(FancyBboxPatch((x, 1), right-x, 143, boxstyle='round,pad=0,rounding_size=6',
                                    fc=face, ec=edge, linestyle=(0, (5, 3.5)), lw=.56))
        text((x+right)/2, 10, label, 8.6, True)

    text(34, 25, 'Greedy order', 7.3, True)
    box(10, 33, 47, 32, copies=3)
    strip(13.3, 36, strips[0])
    text(34, 75, '15 vehicles', 6.3)
    box(7, 89, 55, 36)
    text(34.5, 96, 'Station inputs', 6.8, True)
    text(34.5, 106, r'$\mu_{mk},\ L_k,\ c$', 7.6)
    text(34.5, 117, r'$\sigma=10$ TU', 6.6)
    box(71, 34, 13.5, 89)
    text(77.75, 78.5, 'Fixed model counts', 7.1, True, 90)
    path((59, 51), (71, 51)); path((62, 107), (71, 107))
    path((84.5, 77), (100, 77), (100, 37), (105, 37))
    path((100, 77), (100, 73), (105, 73))
    path((100, 77), (100, 109), (105, 109))
    for y, color, title, formula in [(24, AQUA, 'Handoff risk', r'$1-F(b-w)$'),
                                     (60, GOLD, 'Nominal count', r'$D(s),\ p=\mu$'),
                                     (96, MINT, 'Worker position', '9 states per station')]:
        box(105, y, 66, 26, color)
        text(138, y+7.4, title, 7.05, True)
        text(138, y+18.2, formula, 6.65)
        if y != 60:
            ax.plot([171, 178, 178], [y+13, y+13, 73], color=EDGE, lw=.48)
    path((171, 73), (185, 73))
    box(185, 28, 18, 93)
    text(194, 74.5, 'Local prices and full score', 6.9, True, 90)
    text(153, 134, r'$\alpha=0.25,\quad\beta=0.75$', 7.2)
    path((203, 75), (211, 75), (211, 36), (224, 36))

    box(224, 23, 79, 24, MINT, copies=3)
    text(263.5, 30, 'A  Annealing', 7.5, True)
    text(263.5, 40, 'Swap, reverse, insert', 6.5)
    path((264, 50), (264, 59))
    box(224, 59, 79, 24, AQUA, copies=3)
    text(263.5, 66, 'B  Refinement', 7.5, True)
    text(263.5, 76, 'Check all later jobs', 6.5)
    box(315, 24, 17.5, 62)
    text(323.75, 55, 'Best of three', 7.05, True, 90)
    path((306, 71), (315, 71)); path((324, 86), (324, 108), (306, 108))
    box(224, 96, 82, 25, GOLD)
    text(265, 103, 'C  Final swaps', 7.5, True)
    text(265, 114, r'$\Delta\widehat S<0,\ \Delta D\leq0$', 6.9)
    path((265, 121), (265, 134), (351, 134), (351, 49), (358, 49))
    text(302, 128, 'Fixed sequence', 6.2, italic=True)

    text(381.5, 25, 'HEIJUNKA+', 7.1, True)
    box(358, 33, 47, 32)
    strip(361.3, 36, strips[1])
    box(356, 78, 51, 23)
    text(381.5, 85, 'Comparator', 6.9, True)
    text(381.5, 94, 'Same order mix', 6.1)
    box(415, 28, 15, 76)
    text(422.5, 66, '100 shared draws', 7.1, True, 90)
    path((405, 49), (415, 49)); path((407, 90), (415, 90))
    for y, label, expr, col in [(33, 'Return', r'$b_T=\min(c,L)$', MINT), (77, 'Open', r'$b_T=L$', AQUA)]:
        box(438, y, 42, 24, col)
        text(459, y+7, label, 7.0, True)
        text(459, y+17, expr, 6.1)
        path((430, y+12), (438, y+12))
    path((459, 57), (459, 66), (482, 66), (482, 127), (475, 127))
    path((459, 101), (459, 115))
    box(361, 115, 114, 23)
    text(418, 122, 'Paired difference', 7.0, True)
    text(418, 132, 'Handoffs per schedule', 6.5, italic=True)
    save(fig, folder, 'pipeline', 'Fixed vehicle sequences and common evaluation scenarios')


def layout_effects(folder, layouts, lengths, diff, paired):
    fig = canvas(234, 174)
    ax = fig.add_axes((.126, .17, .855, .70))
    ax.set(ylim=(-.55, 6.6), xlim=(-11.8, 8), xticks=range(-10, 9, 2))
    ax.axvline(0, lw=.8, color='#555555')
    ax.axhline(.55, color=GRID, lw=.55)
    levels = np.unique(lengths)
    ax.set_yticks(np.arange(7), ['All'] + [str(v) for v in levels[::-1]])
    ax.set_xlabel('HEIJUNKA+ minus long hybrid (handoffs)', labelpad=3)
    ax.set_ylabel('Vehicles per schedule', labelpad=1)
    for i, t in enumerate(levels):
        keys = np.unique(layouts[lengths == t])
        means = np.array([diff[layouts == key].mean(0) for key in keys])
        for row, (d0, d1) in enumerate(means[means[:, 0].argsort()]):
            y = 6 - i + (row - 5.5)*.059
            ax.plot([d0, d1], [y, y], color='#ababab', lw=.42)
            ax.plot(d0, y, 'o', ms=2.4, mew=0, color=BLUE, label='Return' if row == i == 0 else None)
            ax.plot(d1, y, '^', ms=2.7, mew=.58, mfc='white', color=RUST, label='Open' if row == i == 0 else None)
    for j, y, ink, marker in [(0, .17, BLUE, 'o'), (4, -.17, RUST, '^')]:
        lo, hi = paired['ci95'][j]
        ax.plot([lo, hi], [y, y], color=ink, lw=1.4)
        ax.plot(paired['mean_delta'][j], y, marker, color=ink, ms=4, mfc='white' if j else ink, mew=.9)
    ax.legend(loc='lower center', bbox_to_anchor=(.5, 1.003), ncol=2, frameon=False, markerscale=1.8,
              handlelength=1, handletextpad=.35, borderaxespad=0)
    save(fig, folder, 'boundary', 'Paired effects by layout and terminal rule, 720 new orders')


def grid_figure(folder, lock):
    fig = canvas(486, 146)
    grid = lock['grid']
    names = ['0', '0.25', '0.5', '0.75', '1']
    keys = [[a + '/' + b for b in names] for a in names]
    for i, (col, title, end) in enumerate([('events', 'a   Simulated handoffs', '#8ec9e1'),
                                           ('nominal', 'b   Nominal handoffs', '#f2b888')]):
        ax = fig.add_axes((.092 + .49*i, .215, .398, .65))
        z = np.array([[grid[k][col] for k in row] for row in keys])
        cmap = colors.LinearSegmentedColormap.from_list('magnitude', ['#ffffff', end])
        ax.imshow(z, cmap=cmap, interpolation='nearest', aspect='auto')
        ax.set_xticks(range(5), names); ax.set_yticks(range(5), names)
        ax.tick_params(length=0, pad=2.5)
        ax.set_xlabel(r'Two-predecessor weight $\beta$', labelpad=1.3)
        ax.set_ylabel(r'Nominal weight $\alpha$', labelpad=1)
        ax.set_title(title, loc='left', pad=5, size=9, weight='bold')
        for u, row in enumerate(keys):
            for v, k in enumerate(row):
                failed = any(grid[k][c] > grid['---'][c] for c in ('nominal', 'open_nominal'))
                ax.text(v, u, f'{z[u,v]:.2f}' + (' ×' if failed else ''), ha='center', va='center',
                        weight='bold' if k == lock['grid_pick'] else 'normal', size=8)
                if k == lock['grid_pick']:
                    ax.add_patch(Rectangle((v-.49, u-.48), .98, .96, ec='black', fc='none', lw=1.25))
    save(fig, folder, 'weights', 'Development sweep with the two nominal constraints applied')


def contrasts(folder, effects):
    fig = canvas(486, 130)
    labels = ['A', 'B', 'C', 'AB', 'AC', 'BC', 'ABC']
    for i, title in enumerate(['a   Simulated handoffs', 'b   Nominal handoffs']):
        ax = fig.add_axes((.062 + .495*i, .207, .406, .65))
        ax.set_title(title, loc='left', size=9, pad=5, weight='bold')
        ax.set_yticks(range(7), labels); ax.set_ylim(6.5, -.5)
        ax.axhline(2.5, color=GRID, lw=.6); ax.axvline(0, color=EDGE, lw=.65)
        ax.set(xlim=(-15, 10) if i == 0 else (-3.75, 1.25), xlabel='Factorial contrast (handoffs per schedule)')
        ax.xaxis.labelpad = 2
        for y, key in enumerate(labels):
            ci = effects[key]['ci95'][i]
            color = BLUE if y < 3 else RUST
            ax.plot(ci, [y, y], lw=1.15, color=color, marker='|', ms=3.3, mew=.8)
            ax.plot(effects[key]['contrast'][i], y, 'o' if y < 3 else 'D', color=color, ms=3.7,
                    mfc=color if y < 3 else 'white', mew=.8)
    save(fig, folder, 'contrasts', 'Main effects and interactions in the single-start factorial experiment')


def training(folder, diag):
    fig = canvas(234, 126)
    ax = fig.add_axes((.135, .226, .848, .75), xlim=(-2, 102), ylim=(-.45, 5.45))
    ax.axvline(50, lw=.7, ls=(0, (3, 2)), color=EDGE)
    labels = sorted(map(int, diag['by_length']))
    ax.set_yticks(range(len(labels)), [str(t) for t in labels[::-1]])
    ax.set_xlabel('Training actions on exhausted models (%)', labelpad=2.0)
    ax.set_ylabel('Vehicles per schedule', labelpad=1)
    for i, t in enumerate(labels):
        p = sorted(100 * line['invalid'] / diag['actions'] * diag['all']['lines']
                   for line in diag['by_layout'].values() if line['length'] == t)
        row = len(labels)-i-1
        ax.scatter(p, row+np.linspace(-.31, .31, len(p)), color=BLUE, s=5.3, edgecolors='none')
        ax.plot(diag['by_length'][str(t)]['invalid_pct'], row, 'D', mfc='white', color=RUST, mew=1, ms=4.1)
    save(fig, folder, 'training', 'Invalid training actions for each of the 216 local policies')


def draw_figures(folder: Path, strips, layouts, lengths, diff, paired, lock, stress, diag):
    with mpl.rc_context({'font.family': 'serif', 'font.serif': ['Times New Roman'], 'mathtext.fontset': 'cm',
                         'font.size': 8, 'axes.spines.right': False, 'axes.spines.top': False, 'axes.linewidth': .5,
                         'xtick.major.size': 2, 'ytick.major.size': 2, 'xtick.major.width': .55, 'ytick.major.width': .55,
                         'xtick.major.pad': 2, 'ytick.major.pad': 2, 'axes.labelsize': 8.5, 'pdf.fonttype': 42,
                         'axes.unicode_minus': True, 'savefig.bbox': None}):
        pipeline(folder, strips)
        layout_effects(folder, layouts, lengths, diff, paired)
        grid_figure(folder, lock)
        contrasts(folder, stress['interactions'])
        training(folder, diag)
