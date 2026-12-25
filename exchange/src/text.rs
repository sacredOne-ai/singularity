//! The Week 1 text format: one request per input line, one event per output line.
use crate::book::{Book, Event, Kind, Order, Side};
use std::fmt;

#[derive(Debug, PartialEq, Eq)]
pub enum Request {
    New { id: String, side: Side, kind: Kind, qty: u32 },
    Cancel { id: String },
}

/// Read one row: `L id B|S price qty`, `M id B|S 0 qty` or `X id`.
pub fn parse(row: &str) -> Result<Request, String> {
    let bad = || format!("Bad row: {row}");
    let above_zero = |s: &str| s.parse::<u32>().ok().filter(|n| *n > 0).ok_or_else(bad);
    let side = |s: &str| match s {
        "B" => Ok(Side::Buy),
        "S" => Ok(Side::Sell),
        _ => Err(bad()),
    };
    match row.split_whitespace().collect::<Vec<_>>()[..] {
        ["L", id, s, price, qty] => Ok(Request::New {
            id: id.to_string(),
            side: side(s)?,
            kind: Kind::Limit(above_zero(price)?),
            qty: above_zero(qty)?,
        }),
        // A market order has no price; the 0 is only a placeholder.
        ["M", id, s, "0", qty] => Ok(Request::New {
            id: id.to_string(),
            side: side(s)?,
            kind: Kind::Market,
            qty: above_zero(qty)?,
        }),
        ["X", id] => Ok(Request::Cancel { id: id.to_string() }),
        _ => Err(bad()),
    }
}

pub fn apply(book: &mut Book, request: Request) -> Vec<Event> {
    match request {
        Request::New { id, side, kind, qty } => book.submit(&id, side, kind, qty),
        Request::Cancel { id } => vec![book.cancel(&id)],
    }
}

/// Run a whole file. Every row is checked before any of them touches the book.
pub fn run(input: &str) -> Result<String, String> {
    let requests = input
        .trim_start_matches('\u{feff}')
        .lines()
        .filter(|row| !row.trim().is_empty())
        .map(parse)
        .collect::<Result<Vec<_>, _>>()?;
    let mut book = Book::default();
    let mut out = String::new();
    for request in requests {
        for event in apply(&mut book, request) {
            out += &format!("{event}\n");
        }
    }
    for order in book.waiting() {
        out += &format!("OPEN {order}\n");
    }
    Ok(out)
}

impl fmt::Display for Event {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        match self {
            Event::Rest { id, price, qty } => write!(f, "REST {id} {price} {qty}"),
            Event::Fill { incoming, resting, price, qty } => {
                write!(f, "FILL {incoming} {resting} {price} {qty}")
            }
            Event::Expire { id, qty } => write!(f, "EXPIRE {id} {qty}"),
            Event::Cancel { id, qty } => write!(f, "CANCEL {id} {qty}"),
            Event::Reject { id } => write!(f, "REJECT {id}"),
        }
    }
}

impl fmt::Display for Order {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        let side = match self.side {
            Side::Buy => "B",
            Side::Sell => "S",
        };
        write!(f, "{} {side} {} {}", self.id, self.price, self.qty)
    }
}
