// Numba's np.random API uses the legacy MT19937 stream, including rejection draws.
const N: usize = 624;

pub(super) struct Random {
    words: [u32; N],
    index: usize,
}

impl Random {
    pub(super) fn new(seed: u32) -> Self {
        let mut words = [0; N];
        words[0] = seed;
        for i in 1..N {
            let x = words[i - 1];
            words[i] = 1_812_433_253_u32
                .wrapping_mul(x ^ (x >> 30))
                .wrapping_add(i as u32);
        }
        Self { words, index: N }
    }

    fn word(&mut self) -> u32 {
        if self.index == N {
            for i in 0..N {
                let bits = (self.words[i] & 0x8000_0000) | (self.words[(i + 1) % N] & 0x7fff_ffff);
                self.words[i] = self.words[(i + 397) % N]
                    ^ (bits >> 1)
                    ^ if bits & 1 != 0 { 0x9908_b0df } else { 0 };
            }
            self.index = 0;
        }
        let mut x = self.words[self.index];
        self.index += 1;
        x ^= x >> 11;
        x ^= (x << 7) & 0x9d2c_5680;
        x ^= (x << 15) & 0xefc6_0000;
        x ^ (x >> 18)
    }

    pub(super) fn below(&mut self, limit: usize) -> usize {
        let mask = limit.next_power_of_two() - 1;
        loop {
            let x = self.word() as usize & mask;
            if x < limit {
                return x;
            }
        }
    }

    pub(super) fn pair(&mut self, n: usize) -> (usize, usize) {
        let i = self.below(n);
        let j = self.below(n);
        (i.min(j), i.max(j))
    }

    pub(super) fn uniform(&mut self) -> f64 {
        let a = (self.word() >> 5) as f64;
        let b = (self.word() >> 6) as f64;
        (a * 67_108_864.0 + b) / 9_007_199_254_740_992.0
    }
}
