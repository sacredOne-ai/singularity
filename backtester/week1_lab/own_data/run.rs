// Week 1, Guide 01: the practice loop on our own five days.
// Prints: date trade shares fee cash equity simple% log%
//
// Changes from ../practice/run.rs: our own plan; the whole file is checked before
// anything is printed (this fixes bug E); and cash may never go below zero.
use std::{fs, process};

const START_CASH: f64 = 30_000.0;
const FEE_RATE: f64 = 0.001; // 0.1% of the money traded, on every buy and every sale
const SHARES: i64 = 10;
const BUY_DAY: usize = 2;
const SELL_DAY: usize = 4;
const DAYS: usize = 5;

struct Day {
    date: String,
    open: f64,
    close: f64,
}

fn stop(message: String) -> ! {
    eprintln!("{message}");
    process::exit(1)
}

fn price(text: Option<&str>, date: &str) -> f64 {
    match text.and_then(|t| t.trim().parse::<f64>().ok()) {
        Some(p) if p.is_finite() && p > 0.0 => p,
        _ => stop(format!("Bad price on {date}")),
    }
}

/// True for the shape YYYY-MM-DD. Dates in that shape sort correctly as text.
fn is_iso_date(s: &str) -> bool {
    s.len() == 10
        && s.bytes().enumerate().all(|(i, b)| match i {
            4 | 7 => b == b'-',
            _ => b.is_ascii_digit(),
        })
}

fn read_days(path: &str) -> Vec<Day> {
    let text =
        fs::read_to_string(path).unwrap_or_else(|e| stop(format!("Cannot read {path}: {e}")));
    let days: Vec<Day> = text
        .lines()
        .skip(1)
        .map(|line| {
            let mut fields = line.split(',');
            let date = fields.next().unwrap_or("").to_string();
            if !is_iso_date(&date) {
                stop(format!("Bad date \"{date}\": expected YYYY-MM-DD"));
            }
            let open = price(fields.next(), &date);
            let close = price(fields.next(), &date);
            Day { date, open, close }
        })
        .collect();

    for pair in days.windows(2) {
        if pair[0].date == pair[1].date {
            stop(format!("Repeated date {}", pair[1].date));
        }
        if pair[0].date > pair[1].date {
            stop(format!("Dates out of order: {} after {}", pair[1].date, pair[0].date));
        }
    }
    if days.len() != DAYS {
        stop(format!("Expected {DAYS} dates, found {}", days.len()));
    }
    days
}

/// Shares to trade on a day: positive buys, negative sells.
/// It sees only the day number, so it cannot use a price from the future.
fn plan(day: usize) -> i64 {
    match day {
        BUY_DAY => SHARES,
        SELL_DAY => -SHARES,
        _ => 0,
    }
}

fn main() {
    let mut cash = START_CASH;
    let mut shares = 0;
    let mut yesterday: Option<f64> = None;

    for (i, Day { date, open, close }) in read_days("lab_prices.csv").iter().enumerate() {
        let trade = plan(i + 1);
        let traded = trade as f64 * open; // negative for a sale, so cash goes up
        let fee = traded.abs() * FEE_RATE;
        cash -= traded + fee;
        if cash < 0.0 {
            stop(format!("Not enough cash on {date}: short by {:.2}", -cash));
        }
        shares += trade;
        let equity = cash + shares as f64 * close;

        let returns = match yesterday {
            None => "NA NA".to_string(),
            Some(y) => format!("{:.2} {:.2}", 100.0 * (close / y - 1.0), 100.0 * (close / y).ln()),
        };
        println!("{date} {trade} {shares} {fee:.2} {cash:.2} {equity:.2} {returns}");
        yesterday = Some(*close);
    }
}
