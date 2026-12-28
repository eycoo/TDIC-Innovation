pub mod csv;
mod scenarios;
mod search;

use serde::{Deserialize, Serialize};
use std::rc::Rc;

pub const STATIONS: usize = 15;
pub const CYCLE: u8 = 90;
pub const LIMIT: u8 = 150;
pub const DRAWS: u8 = 100;
pub const MAX_UNITS: usize = 400;
const SIGMA: f64 = 10.;

// Brammer, Lutz & Neumann. Freiburg stochastic_mms_dataset @ 3561435,
// main_analysis/Unique_Mut_0/instance306.mix, transposed to model × station.
pub const TIMES: [[u8; STATIONS]; 10] = [
    [
        47, 95, 76, 68, 124, 80, 97, 118, 60, 74, 104, 113, 113, 120, 74,
    ],
    [
        64, 63, 105, 82, 94, 56, 80, 113, 57, 79, 93, 78, 78, 101, 54,
    ],
    [
        97, 82, 74, 117, 74, 107, 111, 95, 112, 98, 55, 79, 55, 113, 42,
    ],
    [
        43, 108, 115, 114, 105, 67, 92, 89, 93, 86, 42, 114, 93, 94, 84,
    ],
    [79, 57, 85, 41, 72, 48, 69, 87, 60, 42, 66, 102, 90, 54, 102],
    [45, 67, 107, 107, 52, 57, 58, 93, 72, 51, 94, 54, 81, 86, 45],
    [
        81, 127, 53, 60, 44, 114, 79, 44, 72, 77, 47, 68, 57, 117, 99,
    ],
    [68, 64, 76, 82, 49, 80, 42, 85, 109, 51, 98, 52, 93, 44, 51],
    [
        72, 97, 106, 69, 67, 68, 56, 75, 81, 81, 106, 99, 108, 116, 95,
    ],
    [
        107, 77, 108, 76, 79, 113, 63, 93, 84, 110, 111, 67, 100, 59, 89,
    ],
];

pub fn letter(model: u8) -> char {
    (b'A' + model) as char
}
pub fn counts(order: &[u8]) -> [usize; 10] {
    let mut n = [0; 10];
    for &m in order {
        n[m as usize] += 1;
    }
    n
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Plan {
    pub order: Vec<u8>,
    pub cells: Vec<[u8; STATIONS]>,
}
impl Plan {
    pub fn mean(&self) -> f64 {
        self.cells
            .iter()
            .flatten()
            .map(|&x| u32::from(x))
            .sum::<u32>() as f64
            / f64::from(DRAWS)
    }
}

#[derive(Clone, PartialEq, Serialize, Deserialize)]
pub struct Review {
    pub initial: Rc<Plan>,
    pub proposal: Option<Rc<Plan>>,
}

fn evaluate(order: Vec<u8>, closed: bool) -> Plan {
    let mut noise = scenarios::Draws::new();
    let mut lag = [[0_f64; DRAWS as usize]; STATIONS];
    let mut cells = vec![[0; STATIONS]; order.len()];
    for (i, &model) in order.iter().enumerate() {
        let cap = if closed && i + 1 == order.len() {
            CYCLE
        } else {
            LIMIT
        };
        for (s, station) in lag.iter_mut().enumerate() {
            let mu = f64::from(TIMES[model as usize][s]);
            for carry in station {
                let finish = *carry + (mu + SIGMA * noise.normal()).clamp(0., LIMIT.into());
                // A handoff transfers the full task and resets this station only.
                if finish > cap.into() {
                    cells[i][s] += 1;
                    *carry = 0.;
                } else {
                    *carry = (finish - f64::from(CYCLE)).max(0.);
                }
            }
        }
    }
    Plan { order, cells }
}

pub fn review(order: Vec<u8>, closed: bool, locked: bool) -> Result<Review, &'static str> {
    if order.is_empty()
        || order.len() > MAX_UNITS
        || order.iter().any(|&m| m as usize >= TIMES.len())
    {
        return Err("Periksa jumlah unit dan kode model pada daftar.");
    }
    let proposal = if locked {
        None
    } else {
        let alternative = search::propose(&order, closed);
        if counts(&alternative) != counts(&order) {
            return Err("Jumlah model berubah. Urutan tidak digunakan.");
        }
        Some(Rc::new(evaluate(alternative, closed)))
    };
    Ok(Review {
        initial: Rc::new(evaluate(order, closed)),
        proposal,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn reference_demand_and_terminal_boundary() {
        let original = csv::parse(csv::EXAMPLE).unwrap();
        let fixed = review(original.clone(), true, true).unwrap();
        assert!(fixed.proposal.is_none());
        assert_eq!(fixed.initial.order, original);
        assert_eq!(fixed.initial.mean(), 11.48);
        assert_eq!(
            fixed.initial.cells[14],
            [91, 24, 39, 100, 7, 96, 99, 92, 99, 81, 0, 62, 0, 99, 0]
        );
        let open = review(original.clone(), false, true).unwrap();
        assert_eq!(open.initial.mean(), 2.72);
        assert_eq!(open.initial.cells[..14], fixed.initial.cells[..14]);
        let planned = review(original, true, false).unwrap();
        let alt = planned.proposal.unwrap();
        assert_eq!(planned.initial, fixed.initial);
        assert_eq!(counts(&alt.order), counts(&planned.initial.order));
        assert_eq!(
            alt.order.iter().copied().map(letter).collect::<String>(),
            "CIECJBDJECJFGBF"
        );
        assert_eq!(alt.mean(), 7.57);
        assert_eq!(
            alt.cells[14],
            [0, 27, 100, 97, 1, 2, 0, 97, 4, 1, 76, 0, 23, 92, 0]
        );
        assert_eq!(alt.cells[6][2], 51);
        assert_eq!(evaluate(alt.order.clone(), false).mean(), 2.52);
    }
    #[test]
    fn open_search_and_short_lists_keep_every_model() {
        for s in [
            vec![0],
            vec![0, 9],
            vec![4; 15],
            csv::parse(csv::EXAMPLE).unwrap(),
        ] {
            let pair = review(s.clone(), false, false).unwrap();
            let alt = pair.proposal.unwrap();
            assert_eq!(counts(&alt.order), counts(&s));
            assert_eq!(alt.cells, evaluate(alt.order.clone(), false).cells);
            assert_eq!(pair.initial.cells[0], [0; STATIONS]);
        }
    }
}
