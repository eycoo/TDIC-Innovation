import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr

from paired_eval import station_counts
from partial_time import bounds


def test_clipped_mass_and_monotone_interval_refinement():
    # For two 110-unit jobs the first cycle's carry is min(20, max(0, P-90)).
    # Integrate over its continuous part and the atom at 20 independently.
    def conditional(w):
        return quad(lambda x: ndtr((110.-x)/10.), 110.-w, 110.)[0]
    exact = .5*conditional(20.) + quad(lambda x: conditional(x-90.) *
            np.exp(-.5*((x-110.)/10.)**2)/(np.sqrt(2*np.pi)*10.), 90., 110.)[0]
    args = np.array([[0, 0]]), np.array([[110.]]), np.array([110.]), 90.
    low, high, *_ = bounds(*args, intervals=8)[0]
    a, b, *_ = bounds(*args, intervals=64)[0]
    assert low < a < exact < b < high
    assert b-a < .2


def test_markov_and_mc_for_two_boundary_conventions():
    args = (np.array([[0, 1, 0, 0, 1, 1, 0, 1]]), np.array([[90.,85.],[109.,78.]]),
            np.array([110.,85.]), 90.)
    low, high, last_low, last_high = bounds(*args, intervals=16)[0]
    noise = np.random.default_rng(67890).normal(0, 10, (8,2,50000))
    values, _ = station_counts(*args, noise)
    assert low <= values[0,6] <= high and last_low <= values[0,2] <= last_high
    assert low < last_low and high < last_high
