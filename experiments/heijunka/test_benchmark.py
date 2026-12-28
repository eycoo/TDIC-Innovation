import numpy as np
import pytest
from scipy.integrate import quad
from scipy.stats import truncnorm

from benchmark import Case, fixed_score, simulate, validate
from hybrid import kernel, costs, span, trace, reinsert


def test_brammer_figure_one():
    seq = np.array([[0, 1, 2, 0, 1, 2], [1, 1, 0, 0, 2, 2]])
    for mu, expected in [(95, [0, 1]), (96, [2, 1])]:
        times = np.array([[mu], [105], [70]], float)
        lengths = np.array([110.])
        assert [fixed_score(s, times, lengths, 90.) for s in seq] == expected
        count, work, _ = simulate(seq, times, lengths, 90., 0., 123, 3)
        np.testing.assert_array_equal(count, np.repeat(expected, 3).reshape(2, 3))
        np.testing.assert_array_equal(work, count * 105)


def test_scenario_pairing_and_truncation():
    mu = np.array([[100.], [110.], [50.]])
    length = np.array([110.])
    plans = np.array([[0, 1], [1, 0], [2, 1], [0, 1]])
    exact = quad(lambda p: truncnorm.pdf(p, -10, 1, loc=100, scale=10)
                 * truncnorm.sf(200-p, -11, 0, loc=110, scale=10), 90, 110)[0]
    result, _, _ = simulate(plans, mu, length, 90., 10., 9876, 25000)
    assert abs(result[0].mean() - exact) < 0.01
    np.testing.assert_array_equal(result[0], result[3])
    reordered = simulate(plans[[1, 0]], mu, length, 90., 10., 9876, 25000)[0]
    np.testing.assert_array_equal(reordered, result[[1, 0]])


def test_search_kernel_and_held_unit():
    mu = np.array([[95., 80.], [105., 70.], [70., 85.]])
    c = Case(1, 0, np.array([2, 2, 2]), np.array([110., 85.]), 90., mu)
    p, risk = kernel(c)
    s = np.array([0, 1, 2, 0, 1, 2])
    assert trace(s[:3], p, risk)[0] == pytest.approx(span(s, costs(p, risk), 0, 3))
    assert np.allclose(risk[:, 1], 0)
    fixed, pos = reinsert(s, 4, p, risk, 1)
    assert pos in {4, 5} and fixed[pos] == 2
    assert fixed[:2].tolist() == [0, 1]
    assert np.delete(fixed, pos).tolist() == [0, 1, 0, 1, 2]
    with pytest.raises(ValueError):
        validate(np.array([[0, 1, 1, 0, 1, 2]]), c.demand)
