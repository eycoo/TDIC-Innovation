"""Build the technical report offline from the frozen paired experiment."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from paired_report import paired_ci
from paper_figures import draw_figures

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'results' / 'paired'
OURS, OLD, RL, GREEDY = 'HEIJUNKA+', 'hybrid_long', 'RLsto', '---'


def read(name):
    return json.loads((DATA / f'{name}.json').read_text(encoding='utf8'))


def interval(bounds):
    return f'[{bounds[0]:.2f}, {bounds[1]:.2f}]'


def table(rows):
    return '\n'.join(' & '.join(f'{v:.2f}' if isinstance(v, float) else str(v) for v in row)
                     + r' \\' for row in rows)


def _matched_ablations():
    # The three archives use the public test orders and the same evaluation draws.
    with np.load(DATA / 'holdout_factors.npz') as f:
        ids, lengths = f['ids'], f['lengths']
        event = f['metrics'].tolist().index('events')
        factors = dict(zip(f['methods'].tolist(), f['values'][:, :, event].T))

    def load_matching(name, anchor):
        with np.load(DATA / (name + '.npz')) as data:
            np.testing.assert_array_equal(data['ids'], ids)
            arms = dict(zip(data['methods'].tolist(), data['values'][:, :, event].T))
        np.testing.assert_array_equal(arms[anchor], factors[OURS])
        return arms

    cross = load_matching('crossovers', OURS)
    numeric = load_matching('numerics', 'ABC/9')
    np.testing.assert_array_equal(cross['greedy'], factors[GREEDY])
    starts = [('None', factors[GREEDY], cross[RL]), ('B', factors['-B-'], cross['RL+B']),
              ('ABC', factors['ABC'], cross['RL+ABC'])]

    one, three = factors['AB-'], numeric['AB/closed']
    with_c, final = factors['ABC'], factors[OURS]
    c_one, c_three = with_c - one, final - three
    contrasts = [('Add C, one start', c_one), ('Add C, three starts', c_three),
                 ('Three vs. one, AB', three - one), ('Three vs. one, ABC', final - with_c),
                 ('Interaction', c_three - c_one)]
    deltas = [b - a for _, a, b in starts] + [d for _, d in contrasts]
    estimates = paired_ci(np.column_stack(deltas), lengths, ids)
    means, bounds = estimates['mean_delta'], estimates['ci95']
    return {
        'startRows': table((label, a.mean(), b.mean(), f'${means[i]:.2f}$', f'${interval(bounds[i])}$')
                           for i, (label, a, b) in enumerate(starts)),
        'restartRows': table((label, f'${means[i]:.3f}$', f'$[{bounds[i][0]:.3f}, {bounds[i][1]:.3f}]$')
                             for i, (label, _) in enumerate(contrasts, start=len(starts))),
    }


def report_numbers(summary, lock, stress, diag, changes):
    fresh, public = summary['fresh'], summary['public']
    def score(panel, name):
        return panel['by_method'][name]['all']

    h, base = (score(fresh, name) for name in (OURS, OLD))
    effect = fresh['paired'][OLD]
    grid, combos = lock['grid'], lock['combinations']
    picked = grid[lock['grid_pick']]
    repeated = stress['paired500']
    runs, num = read('crossovers'), read('numerics')
    training = summary['training']
    delta = effect['mean_delta']
    vals = {
        'reduction': effect['reduction_pct'], 'wins': effect['wtl_events'][0], 'losses': effect['wtl_events'][2],
        'closed': h['events'], 'oldclosed': base['events'], 'open': h['open_events'], 'oldopen': base['open_events'],
        'difference': delta[0], 'openDiff': delta[4], 'closedCI': interval(effect['ci95'][0]),
        'openCI': interval(effect['ci95'][4]), 'last': h['events'] - h['open_events'],
        'oldlast': base['events'] - base['open_events'], 'lastDiff': delta[0] - delta[4],
        'worst': effect['largest_loss']['case'], 'loss': effect['largest_loss']['events'],
        'reverse': int(((changes[:, 0] < 0) & (changes[:, 1] > 0)).sum()),
        'both': int((changes.max(axis=1) < 0).sum()), 'ties': int((changes[:, 1] == 0).sum()),
        'gridWins': sum(k != GREEDY and v['nominal'] <= grid[GREEDY]['nominal'] and
                        v['open_nominal'] <= grid[GREEDY]['open_nominal'] for k, v in grid.items()),
        'bestRisk': grid['0/0.75']['events'], 'rejectNom': grid['0/0.75']['nominal'],
        'threshold': grid[GREEDY]['nominal'], 'openThreshold': grid[GREEDY]['open_nominal'],
        'gridRisk': picked['events'],
        'closedPublic': score(public, OURS)['events'], 'rlPublic': score(public, RL)['events'],
        'rlOpen': score(public, RL)['open_events'], 'published': diag['published_stochastic'],
        'duration': f"{runs['time_ms'][OURS][0]:.3f}", 'priorDuration': f"{runs['time_ms'][OLD][0]:.3f}",
        'rlDuration': f"{runs['time_ms'][RL][0]:.3f}", 'extra': int(runs['portfolio_extra_median']),
        'invalid': diag['all']['invalid_pct'], 'bad': diag['majority_invalid']['lines'],
        'remain': diag['remaining']['lines'], 'remainRL': diag['remaining']['events'][RL],
        'remainH': diag['remaining']['events'][OURS], 'episodes': f"{training['episodes']:,}",
        'nunique': f"{summary['unique']['n']:,}", 'uniqueH': summary['unique']['events'][OURS],
        'uniqueRL': summary['unique']['events'][RL], 'repDiff': repeated['mean_delta'][0],
        'repCI': interval(repeated['ci95'][0]), 'records': f"{sum(summary['checks'].values()):,}",
        'searchMeans': ', '.join(f"{r['mean'][0]:.3f}" for r in summary['seeds']),
        'gridSearch': ', '.join(f"{num['arms'][f'ABC/{i}'][0]:.3f}" for i in (5, 9, 17)),
        'errors': ', '.join(f'{x:.3f}' for x in num['mean_absolute_gap']),
    }
    vals['freshRows'] = table((label, base[col], h[col], f'${delta[j]:.2f}$', f'${interval(effect["ci95"][j])}$')
        for j, label in [(0, 'Return'), (4, 'Open'), (1, 'Nominal'), (3, 'Excess'), (2, 'Residual')]
        for col in [summary['order'][j]])
    vals['boundaryRows'] = table((label, v[0], v[4], v[1]) for label, key in [('Return', 'closed'), ('Open', 'open')]
                                 for v in [num['arms']['AB/' + key]])
    methods = [
        ('old_block', 'Model blocks', 'Sort by model index'),
        ('old_random', 'Random order', 'Shuffle required units'),
        (GREEDY, 'Greedy', 'Next nominal count'),
        ('old_SA', 'Annealing', 'Moves on padded times'),
        ('old_GA', 'Genetic search', 'Recombine sequences'),
        ('old_tabu', 'Tabu search', 'Restrict recent moves'),
        ('old_PPO', 'Linear PPO', 'One linear policy'),
        ('old_adaptive', 'Adaptive selector', 'Choose among five solvers'),
        ('old_short_memory', 'Short memory', 'Two prior jobs only'),
        ('old_no_anneal', 'No annealing', 'Refine Greedy directly'),
        ('old_hybrid', 'Original hybrid', 'One short search + repair'),
        (OLD, 'Long hybrid', 'Sixfold budget + repair'),
        (RL, 'Local RLsto', 'Policy, nominal updates'),
        ('RLsto_sample', 'Sampled RLsto', 'Policy, sampled updates'),
        (OURS, OURS, 'Return-aware ABC, 3 starts'),
    ]
    scores = public['by_method']
    if {k for k, _, _ in methods} != scores.keys():
        raise ValueError('The benchmark table must cover the full public panel.')
    metrics = ['events', 'open_events', 'nominal', 'excess_calls', 'partial_tu']
    matrix = np.array([[scores[k]['small']['events'], scores[k]['large']['events'],
                        *(scores[k]['all'][m] for m in metrics)] for k, _, _ in methods])
    minima = matrix.min(axis=0)
    vals['allRows'] = table((name, detail, *(rf'\textbf{{{v:.2f}}}' if v == best else f'{v:.2f}'
                                            for v, best in zip(row, minima)))
                            for (_, name, detail), row in zip(methods, matrix))
    prior = public['paired'][OLD]
    vals.update(publicOld=score(public, OLD)['events'], publicGain=prior['reduction_pct'],
                publicDiff=prior['mean_delta'][0], publicCI=interval(prior['ci95'][0]),
                rlDelta=public['paired'][RL]['mean_delta'][0], rlCI=interval(public['paired'][RL]['ci95'][0]),
                publicOpen=score(public, OURS)['open_events'], publicOldOpen=score(public, OLD)['open_events'],
                nextGrid=grid['0.25/0.5']['events'] - picked['events'],
                nominalTrade=grid['0/0.75']['nominal'] - picked['nominal'])
    vals.update(_matched_ablations())
    vals['rlRows'] = table((label, d['mean_delta'][0], f"${interval(d['ci95'][0])}$", *d['wtl_events'])
                           for key, label in [('public', 'Public'), ('test', 'Test'), ('fresh', 'New')]
                           for d in [summary[key]['paired'][RL]])
    vals['invalidRows'] = table((t, v['invalid_pct'], *(v['events'][m] for m in (GREEDY, RL, OLD, OURS)))
                                for t, v in diag['by_length'].items())
    vals['selectionRows'] = table((label, x['events'], x['nominal'], x['open_nominal'],
                                   'Yes' if x['nominal'] <= grid[GREEDY]['nominal'] and
                                   x['open_nominal'] <= grid[GREEDY]['open_nominal'] else 'No')
                                  for key, label in [('AB-', 'AB'), ('ABC', 'ABC'), ('short', 'Short ABC'),
                                                     ('open', 'Open AB'), ('stochastic', 'Risk only'),
                                                     ('restart', 'Three starts')] for x in [combos[key]])
    ablations = [GREEDY, 'A--', '-B-', '--C', 'AB-', 'A-C', '-BC', 'ABC', OURS]
    vals['ablationRows'] = table(('Greedy' if k == GREEDY else k.replace('-', ''), x[0], x[1], x[3], x[2])
                                 for k in ablations for x in [summary['surgery'][k]])
    vals['cAlone'] = summary['surgery'][GREEDY][0] - summary['surgery']['--C'][0]
    vals['cAfter'] = f"{summary['surgery']['AB-'][0] - summary['surgery']['ABC'][0]:.3f}"
    vals['bAfter'] = summary['surgery']['A--'][1] - summary['surgery']['AB-'][1]
    vals['intAB'] = stress['interactions']['AB']['contrast'][0]
    vals['stressRows'] = table((f'{s:.1f}', *(r[0] for r in row)) for s, row in zip(stress['sigma'], stress['stress']))
    valcols = [('greedy', 'Greedy'), ('fast', 'Risk tie-break'), (RL, 'Local RLsto'), (OLD, 'Long hybrid'),
               (OURS, OURS), ('RL+B', 'RLsto + B'), ('RL+ABC', 'RLsto + ABC'), ('RL+portfolio', 'RLsto portfolio')]
    vals['latencyRows'] = table((name, *runs['means'][k][:2], *(f'{t:.3f}' for t in runs['time_ms'][k]), r'100\%')
                                for k, name in valcols)
    vals['boundsRows'] = table((name, a['partial_tu'], b[2], b[3], a['open_partial_tu'], b[0], b[1])
                               for k, name in [(GREEDY, 'Greedy'), (RL, 'Local RLsto'), (OLD, 'Long hybrid'), (OURS, OURS)]
                               for a, b in [(score(public, k), public['partial_bounds'][k])])
    return vals


def build():
    summary, lock, stress, diag = map(read, ['summary', 'lock', 'sensitivity', 'training_diagnostics'])
    for file, expected in summary['hashes'].items():
        if sha256((DATA / file).read_bytes()).hexdigest() != expected:
            raise ValueError(f'{file} differs from summary.json; run paired_report.py before building.')
    if lock['parameters'] != dict(alpha=.25, beta=.75, runs=3, pareto=True) or lock['parameters'] != summary['parameters']:
        raise ValueError('The locked method changed. Revise the manuscript before publishing.')
    with np.load(DATA / 'fresh.npz') as f:
        methods, metrics = f['methods'].tolist(), f['metrics'].tolist()
        layout, lengths = f['ids'] // 10, f['lengths']
        x = f['values'][:, :, [metrics.index('events'), metrics.index('open_events')]]
        diff = x[:, methods.index(OURS)] - x[:, methods.index(OLD)]
        row = f['ids'].tolist().index(3060)
        strips = f['sequence'][row, [methods.index(GREEDY), methods.index(OURS)], :lengths[row]]
    paired = summary['fresh']['paired'][OLD]
    np.testing.assert_allclose(diff.mean(0), np.array(paired['mean_delta'])[[0, 4]])
    np.testing.assert_array_equal(np.sort(strips[0]), np.sort(strips[1]))
    values = report_numbers(summary, lock, stress, diag, diff)
    with TemporaryDirectory() as folder:
        work = Path(folder)
        draw_figures(work, strips, layout, lengths, diff, paired, lock, stress, diag)
        with (work / 'numbers.tex').open('w', encoding='utf8') as out:
            for key, value in values.items():
                if isinstance(value, float):
                    value = f'{value:.2f}'
                print(r'\expandafter\def\csname result:' + key + r'\endcsname{' + str(value) + '}', file=out)
        shutil.copyfile(ROOT / 'paper.tex', work / 'paper.tex')
        cmd = ['pdflatex', '-interaction=nonstopmode', '-halt-on-error', '-no-shell-escape', 'paper.tex']
        log = ''
        for _ in range(3):
            run = subprocess.run(cmd, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            log = run.stdout.decode('utf8', 'replace')
            if run.returncode:
                raise RuntimeError(log[-2500:])
        for line in log.splitlines():
            if any(word in line for word in ('Warning', 'Overfull', 'Output written', 'Missing character')):
                print(line)
        if 'undefined references' in log or 'Overfull' in log or 'Missing character' in log:
            raise RuntimeError('Resolve the typesetting errors before replacing the paper.')
        figures = ROOT / 'figures'
        figures.mkdir(exist_ok=True)
        for file in work.iterdir():
            if file.suffix in {'.pdf', '.png'} and file.stem != 'paper':
                shutil.copyfile(file, figures / file.name)
        shutil.copyfile(work / 'paper.pdf', ROOT / 'HEIJUNKA.pdf')


if __name__ == '__main__':
    build()
