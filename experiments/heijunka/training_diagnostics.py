"""Count invalid actions using conservation of demand, not the ambiguous reward -10."""
from paired_study import load, OUT, dump, checksum
import argparse
import json
import numpy as np


def export_if_requested():
    ap = argparse.ArgumentParser()
    ap.add_argument('--checkpoint', help='Export remaining demand from this run’s local final checkpoint')
    cfg = ap.parse_args()
    if not cfg.checkpoint:
        return
    import torch
    data = torch.load(cfg.checkpoint, weights_only=True, map_location='cpu')
    if data['key'] != json.loads((OUT/'training.json').read_text())['config_sha']:
        raise ValueError('Checkpoint does not belong to this training run')
    with np.load(OUT/'rlsto.npz') as a:
        for i in range(6):
            np.testing.assert_array_equal(data['params'][i].detach().numpy(), a[f'p{i}'])
        pending = data['state'][:, :, :32].sum(2).numpy().astype(np.int32)
        np.savez_compressed(OUT/'training_tail.npz', ids=a['ids'], pending=pending, it=data['it'],
                            optimizer_step=data['optimizer']['state'][0]['step'].item(), config_sha=data['key'])


def main():
    export_if_requested()
    groups = load()
    with np.load(OUT/'rlsto.npz') as a, np.load(OUT/'training_tail.npz') as tail:
        ids, steps, episodes = a['ids'], int(a['steps']), a['stats'][:, 0].astype(np.int64)
        np.testing.assert_array_equal(ids, tail['ids'])
        lengths = np.array([groups[k][0].demand.sum() for k in ids])
        pending = tail['pending']
        assert np.all((pending > 0) & (pending <= lengths[:,None]))
        assert tail['it'] * 128 * pending.shape[1] == steps and tail['optimizer_step'] == tail['it']*16
        invalid = steps - (episodes*lengths + (lengths[:,None] - pending).sum(axis=1))
        assert np.all((invalid >= 0) & (invalid < steps))
    with np.load(OUT/'public.npz') as panel:
        names = panel['methods'].tolist()
        focus = ['---','RLsto','hybrid_long','HEIJUNKA+']
        cols = [names.index(name) for name in focus]
        values = panel['values'][:,cols,0]
        np.testing.assert_array_equal(panel['ids']//10, np.repeat(ids, 10))
        events = values.reshape(len(ids), 10, len(cols)).mean(axis=1)
    def subset(ix):
        return dict(lines=int(ix.sum()), invalid_pct=100*float(invalid[ix].mean()/steps),
                    events=dict(zip(focus, events[ix].mean(axis=0))))
    bad = invalid > steps//2
    result = dict(tail=checksum(OUT/'training_tail.npz'), actions=steps*len(ids), invalid=int(invalid.sum()),
                  by_length={str(t):subset(lengths==t) for t in np.unique(lengths)},
                  all=subset(lengths>0), majority_invalid=subset(bad), remaining=subset(~bad),
                  published_stochastic=57.84, paper='https://doi.org/10.1007/s00291-021-00652-x',
                  by_layout={str(k):dict(length=int(t), episodes=int(e), invalid=int(q))
                             for k,t,e,q in zip(ids,lengths,episodes,invalid)})
    dump('training_diagnostics', result)
    print('Policy diagnostics', result['all'], int(bad.sum()), 'majority-invalid lines')


if __name__ == '__main__':
    main()
