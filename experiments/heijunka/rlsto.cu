// Each warp owns one environment. Inputs use 32 slots per quantile, with
// unused slots zeroed. A valid but depleted model is NOT masked in training.
extern "C" __global__ void advance(
    const float *mu, const float *length, const int *spec,
    const float *logits, const float *gumbels, const float *noise,
    const float *demand_uniform, int *resets, float *lag, const float *x,
    float *out, float *history, int envs) {
    int row = blockIdx.x, id = row / envs, lane = threadIdx.x, warp = 0xffffffff;
    int m = spec[id*3], k = spec[id*3+1], n = spec[id*3+2];
    mu += id * 1024;
    x += row*128;
    out += row*128;
    int j = row*32 + lane;
    float logit = lane < m ? logits[j] : -1.e30f;
    float score = logit + gumbels[j];
    float best = score, max_logit = logit;
    for (int offset=16; offset; offset/=2) {
        best = fmaxf(best, __shfl_xor_sync(warp, best, offset));
        max_logit = fmaxf(max_logit, __shfl_xor_sync(warp, max_logit, offset));
    }
    int action = __ffs(__ballot_sync(warp, best == score)) - 1;
    bool valid = x[action] > 0;
    float exp_sum = expf(logit - max_logit);
    for (int offset=16; offset; offset/=2)
        exp_sum += __shfl_xor_sync(warp, exp_sum, offset);
    float logp = __shfl_sync(warp, logit, action) - max_logit - logf(exp_sum);
    float d = x[lane] - (valid && lane == action);
    bool done = __all_sync(warp, d == 0);
    float limit = length[id*32+lane];
    float p = fminf(limit, fmaxf(0.f, mu[action*32+lane] + 10.f*noise[j]));
    float finish = lag[j] + p;
    int overload = __popc(__ballot_sync(warp, lane < k && finish > limit));
    if (lane == 0) {
        history[row*4] = action;
        history[row*4+1] = logp;
        history[row*4+2] = valid ? -overload : -10;
        history[row*4+3] = done;
    }
    if (done) {
        // At least 15 valid steps per episode, so at most 9 resets per 128 steps.
        int reset = __shfl_sync(warp, lane == 0 ? resets[row]++ : 0, 0);
        const float *draw = demand_uniform + (row * 9 + reset) * 300;
        d = 0;
        for (int i=0; i<n; ++i) d += (int)(draw[i]*m) == lane;
    }
    float w = valid ? (done || finish > limit ? 0.f : fmaxf(0.f, finish - 90.f)) : lag[j];
    lag[j] = w;
    out[lane] = d;
    // Equation 15: a binary OR over stations, not a count of affected workers.
    float slack = 1.e30f;
    for (int a=0; a<k; ++a) {
        float pos = __shfl_sync(warp, w, a);
        float bound = __shfl_sync(warp, limit, a);
        if (pos > 0 && lane < m)
            slack = fminf(slack, bound - pos - mu[lane*32+a]);
    }
    out[32+lane] = slack < -6.7448975f;
    out[64+lane] = slack < 0;
    out[96+lane] = slack < 6.7448975f;
}

extern "C" __global__ void returns_gae(const float *history, const float *values,
                                       float *returns, int batch) {
    int r = blockIdx.x * blockDim.x + threadIdx.x;
    if (r >= batch) return;
    float gae = 0;
    for (int t=127; t>=0; --t) {
        int j = t*batch+r;
        float nonterminal = 1.f - history[4*j+3];
        float delta = history[4*j+2] + 0.99f*values[j+batch]*nonterminal - values[j];
        gae = delta + 0.99f*0.95f*nonterminal*gae;
        returns[j] = values[j] + gae;
    }
}
