// PCG64 state from numpy.random.default_rng([7338055, 306, 0]). The draw order
// must stay position → station → scenario for paired comparisons with fresh.npz.
const SEED: u128 = 102325677755910202716700442369097534683;
const STEP: u128 = 47026247687942121848144207491837523525;
const INC: u128 = 15982815114759514320776869485120473667;
const R: f64 = 3.654152885361009;
const AREA: f64 = 0.004928673233974655;
const SCALE: f64 = 4503599627370496.;

pub(super) struct Draws {
    state: u128,
    width: [f64; 256],
    density: [f64; 256],
}

impl Draws {
    pub fn new() -> Self {
        // Equal-area strips, with strip zero covering the tail.
        let mut width = [0.; 256];
        let mut density = [1.; 256];
        width[255] = R;
        density[255] = (-0.5 * R * R).exp();
        width[0] = AREA / density[255];
        for i in (1..255).rev() {
            density[i] = AREA / width[i + 1] + density[i + 1];
            width[i] = (-2. * density[i].ln()).sqrt();
        }
        Self {
            state: SEED,
            width,
            density,
        }
    }

    fn bits(&mut self) -> u64 {
        self.state = self.state.wrapping_mul(STEP).wrapping_add(INC);
        let hi = (self.state >> 64) as u64;
        (hi ^ self.state as u64).rotate_right((hi >> 58) as u32)
    }

    fn uniform(&mut self) -> f64 {
        (self.bits() >> 11) as f64 / (2. * SCALE)
    }

    // NumPy's double-precision normal Ziggurat convention (see NUMPY-LICENSE.txt).
    pub fn normal(&mut self) -> f64 {
        loop {
            let bits = self.bits();
            let i = (bits & 255) as usize;
            let mag = (bits >> 9) & 0x000f_ffff_ffff_ffff;
            let x = (mag as f64 / SCALE) * self.width[i];
            if i == 0 && x >= R {
                loop {
                    let offset = -(-self.uniform()).ln_1p() / R;
                    if -2. * (-self.uniform()).ln_1p() > offset * offset {
                        return if mag & 256 == 0 {
                            R + offset
                        } else {
                            -R - offset
                        };
                    }
                }
            }
            if i == 0
                || (i > 1 && x < self.width[i - 1])
                || self.density[i] + self.uniform() * (self.density[i - 1] - self.density[i])
                    < (-0.5 * x * x).exp()
            {
                return if bits & 256 == 0 { x } else { -x };
            }
        }
    }
}
