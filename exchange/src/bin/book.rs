//! Week 1, Guide 02: run orders.txt from the current folder through the order book.
use std::{fs, process};

fn main() {
    let input = fs::read_to_string("orders.txt").unwrap_or_else(|_| stop("Missing orders.txt"));
    match exchange::text::run(&input) {
        Ok(output) => print!("{output}"),
        Err(message) => stop(&message),
    }
}

fn stop(message: &str) -> ! {
    eprintln!("{message}");
    process::exit(1)
}
