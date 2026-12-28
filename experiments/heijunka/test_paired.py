import numpy as np
import pytest
from scipy.special import ndtr

from benchmark import Case, validate
from paired_eval import evaluate, new_orders, station_counts, actor_plans
from paired_search import transitions, tables, plan, whole, deterministic_delta, marginal
from paired_study import FACTORS, winner


def example():
    return Case(1, 0, np.array([5, 8, 7]), np.array([110., 85., 140.]), 90.,
                np.array([[95., 80., 70.], [105., 70., 115.], [70., 85., 135.]]))


def test_figure_one_and_end_of_day():
    seq = np.array([[0, 1, 2, 0, 1, 2], [1, 1, 0, 0, 2, 2]])
    for first, expected in [(95, [0, 1]), (96, [2, 1])]:
        x, counts = station_counts(seq, np.array([[first], [105], [70.]]), np.array([110.]),
                                   90., np.zeros((6, 1, 1)))
        np.testing.assert_array_equal(counts[:, 0], expected)
        np.testing.assert_array_equal(x[:, 1], expected)
    # Exactly at the station edge, but unable to return by the final cycle.
    x, _ = station_counts(np.array([[0]]), np.array([[105.]]), np.array([110.]),
                          90., np.array([[[100., -200.]]]))
    np.testing.assert_allclose(x[0], [.5, 1., 10., 0., 0., 0., 0., 55.])


def test_conflict_uses_physical_line_time_and_group_boundaries():
    # Station 0 at position 2 and station 1 at position 1 request the same worker.
    mu = np.array([[70., 110.], [110., 110.], [110., 60.], [70., 60.]])
    args = np.array([[0,1,2,3]]), mu, np.array([110.,110.]), 90., np.zeros((4,2,1))
    x, _ = station_counts(*args)
    np.testing.assert_allclose(x[0, [0,1,2,3,7]], [2.,2.,40.,1.,220.])
    assert station_counts(*args, group=1)[0][0, 3] == 0


def test_draws_are_paired_and_independent_of_method_order():
    c = example()
    s = np.repeat(np.arange(3), c.demand)
    a = [(s, .2), (s[::-1], .3)]
    x, y = evaluate(c, a, 712)
    z, w = evaluate(c, a[::-1], 712)
    np.testing.assert_array_equal(x, z[::-1])
    np.testing.assert_array_equal(y, w[::-1])
    np.testing.assert_allclose(x[:, 0], y.mean(1))
    with pytest.raises(RuntimeError):
        evaluate(c, [(s,301.)], 712)
    with pytest.raises(ValueError):
        evaluate(c, [(np.zeros_like(s),1.)], 712)


def test_endpoint_atoms_and_full_path_deltas():
    c = example()
    p, r, end = transitions(c)
    np.testing.assert_allclose(p.sum(-1), 1.)
    np.testing.assert_allclose(r[:, :, 0], 0.)
    np.testing.assert_allclose(p[:, 1, :, 0], 1.)
    assert p[0, 0, 0, -1] == pytest.approx(1.-ndtr(1.5))
    assert end[0, 0, 0] == pytest.approx(ndtr(.5))
    s = np.repeat(np.arange(3), c.demand)
    det = deterministic_delta(s, c.times, c.length, c.cycle, True)
    delta = marginal(s, p, r, end)
    def score(t):
        return np.array(whole(t, p, r, end, c.times, c.length, c.cycle, True))
    initial = score(s)
    for t in [0, 3, 9, len(s)-1]:
        for m in range(3):
            changed = s.copy()
            changed[t] = m
            np.testing.assert_allclose([delta[t,m], det[t,m]], score(changed)-initial, atol=1e-8)


def test_surgery_preserves_demand_and_pareto_checks_both_objectives():
    c = example()
    data = tables(c)
    p, r, end = data[0]
    scores = {}
    for arm, args in FACTORS.items():
        s, _ = plan(c, data, .25, .75, 103, **args)
        validate(s[None], c.demand)
        scores[arm] = np.array(whole(s, p, r, end, c.times, c.length, c.cycle, True))
    for arm in FACTORS:
        if arm.endswith('C'):
            assert np.all(scores[arm] <= scores[arm[:2]+'-'] + 1.e-5)
    assert winner({'---':dict(events=6., nominal=2.,open_nominal=1.),
                   'bad':dict(events=1., nominal=2.,open_nominal=2.),
                   'good':dict(events=4., nominal=1.,open_nominal=1.)}) == 'good'


def test_policy_respects_valid_actions_and_new_demand_is_disjoint():
    c = example()
    actor = tuple(np.zeros(shape, np.float32) for shape in [(128, 64), (1, 64), (64, 64),
                                                           (1, 64), (64, 32), (1, 32)])
    actor[-1][0, :4] = [1., 3., 2., 10.]
    for s, _ in actor_plans(c, actor):
        np.testing.assert_array_equal(s, np.repeat([1, 2, 0], c.demand[[1, 2, 0]]))
    fresh = new_orders([c], 15)[0]
    assert fresh.demand.sum() == c.demand.sum() and not np.array_equal(c.demand, fresh.demand)
