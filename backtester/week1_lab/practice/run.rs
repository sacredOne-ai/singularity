// Week 1, Guide 01: replay one fixed plan over five days of prices.
// Prints: date trade shares fee cash equity simple% log%
//
// Known bug, kept on purpose (test E): it counts rows, not dates, so a repeated
// line shifts the plan by a day. ../own_data/run.rs has the fix.
use std::{fs, process};

const START_CASH: f64 = 1000.0;
const FEE_RATE: f64 = 0.001; // 0.1% of the money traded, on every buy and every sale
const SHARES: i64 = 5;
const BUY_DAY: usize = 2;
const SELL_DAY: usize = 5;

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
    let text = fs::read_to_string("lab_prices.csv")
        .unwrap_or_else(|e| stop(format!("Cannot read lab_prices.csv: {e}")));

    let mut cash = START_CASH;
    let mut shares = 0;
    let mut yesterday: Option<f64> = None;

    for (i, line) in text.lines().skip(1).enumerate() {
        let mut fields = line.split(',');
        let date = fields.next().unwrap_or("");
        let open = price(fields.next(), date);
        let close = price(fields.next(), date);

        let trade = plan(i + 1);
        let traded = trade as f64 * open; // negative for a sale, so cash goes up
        let fee = traded.abs() * FEE_RATE;
        cash -= traded + fee;
        shares += trade;
        let equity = cash + shares as f64 * close;

        let returns = match yesterday {
            None => "NA NA".to_string(),
            Some(y) => format!("{:.2} {:.2}", 100.0 * (close / y - 1.0), 100.0 * (close / y).ln()),
        };
        println!("{date} {trade} {shares} {fee:.2} {cash:.2} {equity:.2} {returns}");
        yesterday = Some(close);
    }
}
