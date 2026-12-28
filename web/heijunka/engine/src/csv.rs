use super::{MAX_UNITS, letter};
use std::fmt::Write;

pub const EXAMPLE: &str = "posisi,model\n1,F\n2,I\n3,E\n4,C\n5,J\n6,B\n7,D\n8,J\n9,F\n10,G\n11,B\n12,J\n13,C\n14,E\n15,C\n";

#[derive(Debug, PartialEq)]
pub struct Row {
    pub number: usize,
    pub model: String,
    pub error: Option<String>,
    pub unknown: bool,
}

#[derive(Debug, PartialEq)]
pub struct Invalid {
    pub message: String,
    pub rows: Vec<Row>,
}
impl Invalid {
    pub fn file(message: impl Into<String>) -> Self {
        Self {
            message: message.into(),
            rows: vec![],
        }
    }
}

// Neither position nor a one-letter model may contain embedded commas or newlines.
fn field(text: &str) -> &str {
    let text = text.trim();
    text.strip_prefix('"')
        .and_then(|s| s.strip_suffix('"'))
        .unwrap_or(text)
        .trim()
}
fn pair(line: &str) -> Option<(&str, &str)> {
    let (a, b) = line.split_once(',')?;
    (!b.contains(',')).then(|| (field(a), field(b)))
}

pub fn parse(text: &str) -> Result<Vec<u8>, Invalid> {
    let mut lines = text.trim_start_matches('\u{feff}').trim_end().lines();
    if lines.next().and_then(pair) != Some(("posisi", "model")) {
        return Err(Invalid::file(
            "Gunakan judul kolom posisi,model dan pemisah koma.",
        ));
    }
    let n = lines.clone().count();
    if n == 0 {
        return Err(Invalid::file(
            "Tambahkan setidaknya satu baris data di bawah judul kolom.",
        ));
    }
    if n > MAX_UNITS {
        return Err(Invalid::file(format!(
            "Berkas memuat {n} baris. Pisahkan rencana menjadi paling banyak {MAX_UNITS} unit per berkas."
        )));
    }
    let mut ordered = vec![0; n];
    let mut seen = vec![0; n];
    let mut rows = Vec::with_capacity(n);
    for (i, line) in lines.enumerate() {
        let number = i + 1;
        let mut row = Row {
            number,
            model: String::new(),
            error: None,
            unknown: false,
        };
        if let Some((position, model)) = pair(line) {
            row.model = model.chars().take(12).collect();
            let mut errors = vec![];
            row.unknown = !matches!(model.as_bytes(), [b'A'..=b'J']);
            if row.unknown {
                errors.push("Gunakan satu kode A sampai J.".into());
            }
            if let Some(pos) = position
                .parse::<usize>()
                .ok()
                .filter(|p| (1..=n).contains(p))
            {
                let first = &mut seen[pos - 1];
                if *first != 0 {
                    errors.push(format!(
                        "Posisi {pos} sudah dipakai baris {first}. Ganti posisi."
                    ));
                } else {
                    *first = number;
                    if !row.unknown {
                        ordered[pos - 1] = model.as_bytes()[0] - b'A';
                    }
                }
            } else {
                errors.push(format!("Isi posisi dengan bilangan bulat 1 sampai {n}."));
            }
            if !errors.is_empty() {
                row.error = Some(errors.join(" "));
            }
        } else {
            row.error = Some("Isi dua kolom posisi dan model, dipisahkan satu koma.".into());
        }
        rows.push(row);
    }
    let count = rows.iter().filter(|r| r.error.is_some()).count();
    if count == 0 {
        Ok(ordered)
    } else {
        Err(Invalid {
            message: format!("{count} baris ditolak"),
            rows,
        })
    }
}

pub fn export(order: &[u8]) -> String {
    let mut text = String::from("posisi,model\r\n");
    for (i, &m) in order.iter().enumerate() {
        write!(&mut text, "{},{}\r\n", i + 1, letter(m)).unwrap();
    }
    text
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn reject_each_offending_record_without_shifting_the_next_one() {
        let bad = EXAMPLE.replace("4,C", "4,K").replace("11,B", "11,K");
        let invalid = parse(&bad).unwrap_err();
        assert_eq!(
            invalid
                .rows
                .iter()
                .filter(|r| r.unknown)
                .map(|r| r.number)
                .collect::<Vec<_>>(),
            [4, 11]
        );
        let invalid = parse("posisi,model\n2,A\n2,C\n3,D,F\n\n9,B\n0,b").unwrap_err();
        assert_eq!(
            invalid
                .rows
                .iter()
                .filter(|r| r.error.is_some())
                .map(|r| r.number)
                .collect::<Vec<_>>(),
            [2, 3, 4, 5, 6]
        );
        for s in [
            "",
            "model,posisi\nA,1",
            "posisi,model\n",
            "posisi,model\n1,",
            "posisi,model\n1,AA",
        ] {
            assert!(parse(s).is_err());
        }
        assert!(parse(&export(&[0; MAX_UNITS + 1])).is_err());
    }
    #[test]
    fn respect_position_and_allow_spreadsheet_quotes_bom_and_crlf() {
        let order = parse("\u{feff}\"posisi\",\"model\"\r\n2,\"J\"\r\n1, A\r\n").unwrap();
        assert_eq!(order, [0, 9]);
        assert_eq!(export(&order), "posisi,model\r\n1,A\r\n2,J\r\n");
        assert_eq!(parse(&export(&[9; MAX_UNITS])).unwrap(), [9; MAX_UNITS]);
    }
}
