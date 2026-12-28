"""Brammer et al. (2022), §§4–5. GPU port of the PPO2 defaults from stable-baselines 2.7.0."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import time

import numpy as np
import torch

from benchmark import HERE, DIGEST, load

STEPS = 50_000_000
ROLLOUT = 128
ENVS = 5
SEED = 20261228
BATCH = ROLLOUT * ENVS
UPDATES = STEPS // BATCH
OUT = HERE / 'results' / 'paired'
CACHE = HERE.parents[1] / 'build' / 'heijunka-ppo'
SOURCE = HERE / 'rlsto.cu'


def ortho(count, inp, out, pad_in, pad_out, scale):
    matrix = torch.randn(count, max(inp, out), min(inp, out), device='cuda')
    q, r = torch.linalg.qr(matrix, mode='reduced')
    q *= r.diagonal(dim1=1, dim2=2).sign().unsqueeze(1)
    result = torch.zeros(count, pad_in, pad_out, device='cuda')
    result[:, :inp, :out] = (q if inp >= out else q.mT) * scale
    return result


def network(sizes, actor):
    b = len(sizes)
    head = 32 if actor else 1
    w1 = torch.zeros(b, 128, 64, device='cuda')
    w3 = torch.empty(b, 64, head, device='cuda')
    for m in sorted(set(sizes)):
        lines = [i for i, s in enumerate(sizes) if s == m]
        first = ortho(len(lines), 4*m, 64, 4*m, 64, math.sqrt(2))
        w1.view(b, 4, 32, 64)[lines, :, :m] = first.view(len(lines), 4, m, 64)
        w3[lines] = ortho(len(lines), 64, m if actor else 1, 64, head, .01 if actor else 1.)
    return [torch.nn.Parameter(v) for v in (w1, torch.zeros(b, 1, 64, device='cuda'),
            ortho(b, 64, 64, 64, 64, math.sqrt(2)), torch.zeros(b, 1, 64, device='cuda'),
            w3, torch.zeros(b, 1, head, device='cuda'))]


def forward(x, net):
    a, b, c, d, e, f = net
    y = torch.baddbmm(b, x, a).tanh()
    y = torch.baddbmm(d, y, c).tanh()
    return torch.baddbmm(f, y, e)


class Train:
    def __init__(self, groups):
        self.ids = sorted(groups)
        b = self.b = len(self.ids)
        rng = np.random.default_rng(SEED)
        dims, times, lengths = [], np.zeros((b, 32, 32), np.float32), np.zeros((b, 32), np.float32)
        x = np.zeros((b, ENVS, 128), np.float32)
        for i, idx in enumerate(self.ids):
            c = groups[idx][0]
            m, k = c.times.shape
            n = int(c.demand.sum())
            if not (15 <= n <= 300 and m <= 32 and k <= 32 and c.cycle == 90):
                raise ValueError('Kernel requires the Freiburg main layouts')
            dims.append((m, k, n))
            times[i, :m, :k], lengths[i, :k] = c.times, c.length
            x[i, :, :m] = rng.multinomial(n, np.full(m, 1/m), ENVS)
        self.mu = torch.as_tensor(times, device='cuda')
        self.length = torch.as_tensor(lengths, device='cuda')
        self.spec = torch.tensor(dims, dtype=torch.int32, device='cuda')
        self.pad = torch.arange(32, device='cuda')[None, None, :] >= self.spec[:, 0, None, None]
        self.actor = network([s[0] for s in dims], True)
        self.critic = network([s[0] for s in dims], False)
        self.params = self.actor + self.critic
        self.opt = torch.optim.Adam(self.params, lr=.00025, eps=1e-5, capturable=True, fused=True)
        self.state = torch.as_tensor(x, device='cuda')
        self.lag = torch.zeros(b, ENVS, 32, device='cuda')
        self.stats = torch.zeros(b, 4, device='cuda')
        src = SOURCE.read_text(encoding='utf-8')
        self.advance = torch.cuda._compile_kernel(src, 'advance')
        self.gae = torch.cuda._compile_kernel(src, 'returns_gae')
        self.line = torch.arange(b, device='cuda')[:, None]

    @torch.no_grad()
    def sample(self):
        b, n = self.b, self.b * ENVS
        x = torch.empty(ROLLOUT+1, b, ENVS, 128, device='cuda')
        x[0].copy_(self.state)
        history = torch.empty(ROLLOUT, b, ENVS, 4, device='cuda')
        g = torch.empty(ROLLOUT, b, ENVS, 32, device='cuda').exponential_().log_().neg_()
        noise = torch.randn_like(g)
        demand = torch.rand(n, 9, 300, device='cuda')
        resets = torch.zeros(n, dtype=torch.int32, device='cuda')
        for t in range(ROLLOUT):
            logits = forward(x[t], self.actor)
            self.advance(grid=(n, 1, 1), block=(32, 1, 1), args=[self.mu, self.length, self.spec,
                         logits, g[t], noise[t], demand, resets, self.lag, x[t], x[t+1], history[t], ENVS])
        self.state.copy_(x[-1])
        flat = x.transpose(0, 1).reshape(b, BATCH + ENVS, 128)
        values = forward(flat, self.critic).squeeze(-1)
        # GAE traverses time × layout × environment, unlike the policy minibatch.
        ordered = values.view(b, ROLLOUT+1, ENVS).transpose(0, 1).contiguous()
        returns = torch.empty(ROLLOUT, b, ENVS, device='cuda')
        self.gae(grid=((n+127)//128, 1, 1), block=(128, 1, 1), args=[history, ordered, returns, n])
        h = history.transpose(0, 1).reshape(b, BATCH, 4)
        self.stats[:, 0].add_(h[:, :, 3].sum(1))
        self.stats[:, 1].add_((h[:, :, 2] == -10).sum(1))
        self.stats[:, 2].add_(-h[:, :, 2].sum(1))
        self.stats[:, 3].add_(values[:, :-ENVS].mean(1))
        return flat[:, :-ENVS], h, returns.transpose(0, 1).reshape(b, BATCH), values[:, :-ENVS]

    def update(self):
        x, hist, targets, old = self.sample()
        for _ in range(4):
            order = torch.rand(self.b, BATCH, device='cuda').argsort(1)
            for columns in order.chunk(4, dim=1):
                ix = self.line, columns
                obs, info, ret, prev = x[ix], hist[ix], targets[ix], old[ix]
                adv = ret - prev
                adv = (adv - adv.mean(1, keepdim=True)) / (adv.std(1, correction=0, keepdim=True) + 1.e-8)
                lp = forward(obs, self.actor).masked_fill(self.pad, -1.e9).log_softmax(-1)
                logp = lp.gather(2, info[:, :, :1].long()).squeeze(-1)
                ratio = (logp - info[:, :, 1]).exp()
                gain = torch.minimum(adv*ratio, adv*ratio.clamp(.8, 1.2))
                value = forward(obs, self.critic).squeeze(-1)
                clipped = prev + (value-prev).clamp(-.2, .2)
                vf = torch.maximum((ret-value).square(), (ret-clipped).square())
                entropy = -(lp.exp() * lp).sum(2)
                loss = (.25*vf - gain - .01*entropy).mean(1).sum()
                self.opt.zero_grad(set_to_none=True)
                loss.backward()
                # Independent PPOs: clipping the norm across lines couples unrelated gradients.
                grads = [g for p in self.params if (g := p.grad) is not None]
                if len(grads) != len(self.params):
                    raise RuntimeError('Disconnected PPO parameter')
                norms = torch.stack([g.flatten(1).norm(dim=1) for g in grads]).norm(dim=0)
                scale = (.5 / (norms + 1.e-8)).clamp_max(1.)[:, None, None]
                for g in grads:
                    g.mul_(scale)
                self.opt.step()

    def save(self, path, it, key):
        if not all(torch.isfinite(x).all().item() for x in self.params + [self.stats]):
            raise ArithmeticError('PPO nonfinite; retaining the previous checkpoint')
        data = dict(key=key, it=it, params=self.params, optimizer=self.opt.state_dict(),
                    state=self.state, lag=self.lag, rng=torch.cuda.get_rng_state(), stats=self.stats)
        tmp = path.with_suffix('.tmp')
        torch.save(data, tmp)
        os.replace(tmp, path)

    def restore(self, path, key):
        if not path.exists():
            return 0
        record = torch.load(path, map_location='cuda', weights_only=True)
        if record['key'] != key:
            raise ValueError('Checkpoint protocol mismatch')
        for w, v in zip(self.params, record['params']):
            w.data.copy_(v)
        self.opt.load_state_dict(record['optimizer'])
        self.state.copy_(record['state'])
        self.lag.copy_(record['lag'])
        self.stats.copy_(record['stats'])
        torch.cuda.set_rng_state(record['rng'].cpu())
        return record['it']


@torch.no_grad()
def check_rollout(train):
    obs, history, returns, values = train.sample()
    x = obs.cpu().numpy().reshape(train.b, ROLLOUT, ENVS, 128)
    hist = history.cpu().numpy().reshape(train.b, ROLLOUT, ENVS, 4)
    val = values.cpu().numpy().reshape(train.b, ROLLOUT, ENVS)
    tail = forward(train.state, train.critic).cpu().numpy().squeeze(-1)
    expected = np.empty_like(val)
    gae = np.zeros_like(tail)
    for t in reversed(range(ROLLOUT)):
        h = hist[:, t]
        gae = h[:, :, 2] + (1-h[:, :, 3]) * (.99*tail + .99*.95*gae) - val[:, t]
        tail = val[:, t]
        expected[:, t] = gae + tail
    np.testing.assert_allclose(returns.cpu().numpy(), expected.reshape(train.b, BATCH), atol=.002)
    action = hist[:, :-1, :, 0].astype(int)
    remaining = x[:, :-1, :, :32]
    invalid = np.take_along_axis(remaining, action[..., None], axis=-1)[..., 0] == 0
    assert invalid.any() and np.all(hist[:, :-1, :, 2][invalid] == -10)
    np.testing.assert_array_equal(x[:, 1:][invalid], x[:, :-1][invalid])
    delta = remaining.sum(-1) - x[:, 1:, :, :32].sum(-1)
    assert np.all(delta[(~invalid) & (hist[:, :-1, :, 3] == 0)] == 1)
    assert np.isin(x[:, :, :, 32:], [0, 1]).all()


def main(smoke):
    torch.manual_seed(SEED)
    torch.set_num_threads(1)
    torch.backends.cuda.matmul.allow_tf32 = True
    groups = load()
    CACHE.mkdir(exist_ok=True, parents=True)
    OUT.mkdir(exist_ok=True, parents=True)
    checkpoint = CACHE / ('probe.pt' if smoke else 'train.pt')
    key = hashlib.sha256(SOURCE.read_bytes() + Path(__file__).read_bytes() + DIGEST.encode()).hexdigest()
    info = dict(source='https://doi.org/10.1007/s00291-021-00652-x', data=DIGEST, config_sha=key,
                reference='https://github.com/hill-a/stable-baselines/tree/v2.7.0/stable_baselines/ppo2',
                layers=[64, 64], activation='tanh', reward='negative overload; invalid -10, unchanged state',
                observation='remaining demands, binary any overload at clipped q25/q50/q75',
                inference='highest valid logit; nominal transitions for offline sequence, no evaluation draws',
                demand='fresh independent equal-probability multinomial per episode, fixed T by layout',
                seed=SEED, steps_per_layout=STEPS, layouts=len(groups), parallel_envs_per_layout=ENVS,
                rollout=ROLLOUT, epochs=4, minibatches=4, lr=.00025, gamma=.99, gae=.95, entropy=.01,
                vf_coef=.5, grad_norm=.5, clip=.2, adam_eps=1e-5, torch=str(torch.__version__),
                device=torch.cuda.get_device_name(), tf32=True,
                differences='PyTorch GPU reimplementation, not author code. Parallel environments, seed, initialization details and inference transitions not fully specified in accessible paper.')
    if not smoke:
        (OUT / 'training.json').write_text(json.dumps(info, indent=2), encoding='utf-8')
    train = Train(groups)
    if smoke:
        check_rollout(train)
        checkpoint.unlink(missing_ok=True)
    it = train.restore(checkpoint, key)
    print('RLsto', train.b, 'policies; resume at', it*BATCH, 'steps each.', flush=True)
    stop = 12 if smoke else UPDATES
    if it < stop:
        stream = torch.cuda.Stream()
        stream.wait_stream(torch.cuda.current_stream())
        with torch.cuda.stream(stream):
            for _ in range(min(2, stop - it)):
                train.update()
                it += 1
        torch.cuda.current_stream().wait_stream(stream)
        graph = torch.cuda.CUDAGraph()
        with torch.cuda.graph(graph, stream=stream):
            train.update()
        print('Captured optimizer and environment.', flush=True)
        started, start_it = time.perf_counter(), it
        while it < stop:
            end = min(stop, it + (10 if it <= 2 else 250))
            for _ in range(it, end):
                graph.replay()
            it = end
            torch.cuda.synchronize()
            duration = time.perf_counter() - started
            steps = it * BATCH
            throughput = (it-start_it)*BATCH*train.b/duration
            print(f'{steps:,}/{STEPS:,} per policy; {throughput:,.0f} transitions/s; '
                  f'episodes={train.stats[:, 0].mean().item():.1f}; score={train.stats[:, 2].mean().item()/steps:.4f}', flush=True)
            train.save(checkpoint, it, key)
    if smoke:
        check = Train(groups)
        assert check.restore(checkpoint, key) == stop
        assert all(torch.equal(p, q) for p, q in zip(train.params, check.params))
        assert torch.all(train.stats[:, 0] > 0) and torch.all(train.state[:, :, :32] >= 0)
        assert (train.opt.state[train.actor[0]]['step'].item() == stop*16)
        checkpoint.unlink()
        print('Checkpoint round trip and update counters passed.')
        return
    assert it * BATCH == STEPS and train.opt.state[train.actor[0]]['step'].item() == it*16
    np.savez_compressed(OUT / 'rlsto.npz', ids=train.ids, steps=STEPS, stats=train.stats.cpu().numpy(),
                        **{f'p{i}': t.detach().cpu().numpy() for i, t in enumerate(train.actor)})
    print('Finished', STEPS*train.b, 'transitions.', flush=True)


if __name__ == '__main__':
    arg = argparse.ArgumentParser()
    arg.add_argument('--smoke', action='store_true')
    main(arg.parse_args().smoke)
