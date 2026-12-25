//! Tests A-E from Week 1, Guide 01, section 7, done the way the validator does them:
//! change one thing in a copy of the program or the prices, compile, run.
use std::{fs, path::PathBuf, process::Command};

const PRACTICE: &str = include_str!("../week1_lab/practice/run.rs");
const PRACTICE_PRICES: &str = include_str!("../week1_lab/practice/lab_prices.csv");
const EXPECTED: &str = include_str!("../week1_lab/practice/expected.txt");
const OWN: &str = include_str!("../week1_lab/own_data/run.rs");
const OWN_PRICES: &str = include_str!("../week1_lab/own_data/lab_prices.csv");
const OWN_OUTPUT: &str = include_str!("../week1_lab/own_data/actual.txt");

/// Compile and run in a folder of its own. Ok(stdout), or Err(stderr) if it stopped.
fn run(name: &str, program: &str, prices: &str) -> Result<String, String> {
    let dir = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join(name);
    fs::create_dir_all(&dir).unwrap();
    fs::write(dir.join("run.rs"), program).unwrap();
    fs::write(dir.join("lab_prices.csv"), prices).unwrap();
    let built = Command::new("rustc")
        .args(["--edition", "2021", "run.rs", "-o", "demo"])
        .current_dir(&dir)
        .output()
        .unwrap();
    assert!(built.status.success(), "{}", String::from_utf8_lossy(&built.stderr));
    let out = Command::new(dir.join("demo")).current_dir(&dir).output().unwrap();
    if out.status.success() {
        Ok(String::from_utf8(out.stdout).unwrap())
    } else {
        Err(String::from_utf8(out.stderr).unwrap())
    }
}

/// Replace text that must be there, so a test can't pass by changing nothing.
fn swap(text: &str, from: &str, to: &str) -> String {
    assert_eq!(text.matches(from).count(), 1, "{from:?}");
    text.replace(from, to)
}

fn final_equity(output: &str) -> &str {
    output.lines().last().unwrap().split(' ').nth(5).unwrap()
}

/// Our program following the practice plan, to run tests A-E on it too.
fn own_with_practice_plan() -> String {
    let p = swap(OWN, "START_CASH: f64 = 30_000.0", "START_CASH: f64 = 1000.0");
    let p = swap(&p, "SHARES: i64 = 10", "SHARES: i64 = 5");
    swap(&p, "SELL_DAY: usize = 4", "SELL_DAY: usize = 5")
}

fn both() -> [(&'static str, String); 2] {
    [("practice", PRACTICE.to_string()), ("own", own_with_practice_plan())]
}

#[test]
fn unchanged_matches_expected() {
    for (name, program) in both() {
        assert_eq!(run(&format!("0_{name}"), &program, PRACTICE_PRICES).unwrap(), EXPECTED);
    }
}

#[test]
fn a_no_fee() {
    for (name, program) in both() {
        let program = swap(&program, "FEE_RATE: f64 = 0.001", "FEE_RATE: f64 = 0.0");
        let out = run(&format!("a_{name}"), &program, PRACTICE_PRICES).unwrap();
        assert_eq!(final_equity(&out), "1040.00");
    }
}

#[test]
fn b_flat_prices_cost_only_the_fees() {
    let flat: String = PRACTICE_PRICES
        .lines()
        .enumerate()
        .map(|(i, l)| if i == 0 { format!("{l}\n") } else { format!("{},100,100\n", &l[..10]) })
        .collect();
    for (name, program) in both() {
        assert_eq!(final_equity(&run(&format!("b_{name}"), &program, &flat).unwrap()), "999.00");
    }
}

#[test]
fn c_a_future_price_never_changes_the_past() {
    let prices = swap(PRACTICE_PRICES, "2026-01-09,110,", "2026-01-09,90,");
    for (name, program) in both() {
        let out = run(&format!("c_{name}"), &program, &prices).unwrap();
        assert_eq!(final_equity(&out), "939.04");
        let first_four = |s: &str| s.lines().take(4).map(String::from).collect::<Vec<_>>();
        assert_eq!(first_four(&out), first_four(EXPECTED));
    }
}

#[test]
fn d_zero_price_stops_the_program() {
    let prices = swap(PRACTICE_PRICES, "2026-01-07,109,99", "2026-01-07,109,0");
    for (name, program) in both() {
        let error = run(&format!("d_{name}"), &program, &prices).unwrap_err();
        assert_eq!(error.trim(), "Bad price on 2026-01-07");
    }
}

#[test]
fn e_repeated_day() {
    let day2 = "2026-01-06,102,110\n";
    let prices = swap(PRACTICE_PRICES, day2, &day2.repeat(2));
    // The practice program has the bug the guide describes; ours must refuse.
    let practice = run("e_practice", PRACTICE, &prices).unwrap();
    assert_eq!(final_equity(&practice), "993.99");
    let error = run("e_own", &own_with_practice_plan(), &prices).unwrap_err();
    assert_eq!(error.trim(), "Repeated date 2026-01-06");
}

#[test]
fn own_program_refuses_bad_files_and_overspending() {
    let day5 = "2026-01-09,110,108.90\n";
    let program = own_with_practice_plan();
    let short = swap(PRACTICE_PRICES, day5, "");
    assert!(run("short", &program, &short).unwrap_err().contains("Expected 5 dates, found 4"));
    let order = swap(PRACTICE_PRICES, "2026-01-05", "2026-01-08");
    assert!(run("order", &program, &order).unwrap_err().contains("out of order"));
    let format = swap(PRACTICE_PRICES, "2026-01-05", "05-01-2026");
    assert!(run("format", &program, &format).unwrap_err().contains("Bad date"));
    let poor = swap(&program, "START_CASH: f64 = 1000.0", "START_CASH: f64 = 510.0");
    assert!(run("poor", &poor, PRACTICE_PRICES).unwrap_err().contains("Not enough cash"));
}

#[test]
fn own_output_is_current_and_matches_the_formula() {
    let out = run("own_data", OWN, OWN_PRICES).unwrap();
    assert_eq!(out, OWN_OUTPUT);
    let open = |day: usize| -> f64 {
        OWN_PRICES.lines().nth(day).unwrap().split(',').nth(1).unwrap().parse().unwrap()
    };
    let (c, n, b, s) = (30_000.0, 10.0, open(2), open(4));
    let formula = c + n * (s - b) - 0.001 * n * (b + s);
    assert_eq!(final_equity(&out), format!("{formula:.2}"));
}
