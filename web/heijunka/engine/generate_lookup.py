"""Optional regeneration from the repository root with Python 3.10:

    python -m pip install -r experiments/heijunka/requirements.txt
    python web/heijunka/engine/generate_lookup.py

The benchmark loader verifies the Freiburg archive in build/ or downloads it.
Rust builds consume the resulting lookup.bin directly and do not run Python.
"""
import os
from pathlib import Path
import sys

ENGINE = Path(__file__).resolve().parent
STUDY = ENGINE.parents[2] / 'experiments' / 'heijunka'
sys.path.insert(0, str(STUDY))
for key in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS', 'NUMBA_DISABLE_JIT'):
    os.environ[key] = '1'

import numpy as np
from benchmark import load
from paired_search import mixture, tables


def main():
    # Only physical station data enters these tables, never an order or simulation score.
    profile = load()[306][0]
    _, stochastic, nominal = tables(profile)
    price, tail = mixture((stochastic, nominal), alpha=.25, beta=.75)
    # Only the older predecessor can be absent. Keep its sentinel at index 10.
    lookup = np.stack((price, tail))[:, :, :10, :]
    assert lookup.shape == (2, 11, 10, 10)
    lookup.astype('<f8', copy=False).tofile(ENGINE / 'src' / 'search' / 'lookup.bin')


if __name__ == '__main__':
    main()
