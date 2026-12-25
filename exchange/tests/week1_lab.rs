//! Week 1, Guide 02: the lab's cases, the worksheet, and the rules in section 9.
use exchange::book::{Book, Event, Kind, Order, Side};
use exchange::text::{apply, parse, run};
use std::collections::{HashMap, HashSet};
use std::{fs, path::PathBuf};

fn lab(path: &str) -> String {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("week1_lab").join(path);
    fs::read_to_string(&path).unwrap_or_else(|e| panic!("{}: {e}", path.display()))
}

fn check(folder: &str) {
    let output = run(&lab(&format!("{folder}/orders.txt"))).unwrap();
    assert_eq!(output, lab(&format!("{folder}/expected.txt")), "{folder}");
}

#[test]
fn ten_events() { check("."); }
#[test]
fn empty() { check("tests/empty"); }
#[test]
fn no_cross() { check("tests/no_cross"); }
#[test]
fn fifo() { check("tests/fifo"); }
#[test]
fn levels() { check("tests/levels"); }
#[test]
fn cancel() { check("tests/cancel"); }
#[test]
fn sweep() { check("tests/sweep"); }
#[test]
fn my_test() { check("tests/my_test"); }

/// "B:3 C:5 A:4": one side, best first, or "-" when empty.
fn side_text(book: &Book, side: Side) -> String {
    let mut orders: Vec<&Order> = book.waiting().iter().filter(|o| o.side == side).collect();
    orders.sort_by_key(|o| match side {
        Side::Buy => -i64::from(o.price),
        Side::Sell => i64::from(o.price),
    }); // a stable sort, so ties stay in arrival order
    if orders.is_empty() {
        return "-".into();
    }
    orders.iter().map(|o| format!("{}:{}", o.id, o.qty)).collect::<Vec<_>>().join(" ")
}

#[test]
fn worksheet_agrees_with_the_program_after_every_line() {
    let mut book = Book::default();
    let mut traded = 0;
    let (orders, sheet) = (lab("orders.txt"), lab("worksheet.csv"));
    assert_eq!(sheet.lines().count(), 11);
    for (row, input) in sheet.lines().skip(1).zip(orders.lines()) {
        for event in apply(&mut book, parse(input).unwrap()) {
            if let Event::Fill { qty, .. } = event {
                traded += qty;
            }
        }
        let cells: Vec<&str> = row.split(',').collect();
        assert_eq!(cells[1], input);
        assert_eq!(cells[3], side_text(&book, Side::Buy), "bids after {input}");
        assert_eq!(cells[4], side_text(&book, Side::Sell), "asks after {input}");
        assert_eq!(cells[5], traded.to_string(), "traded after {input}");
    }
}

#[test]
fn best_prices_after_line_4() {
    let mut book = Book::default();
    assert_eq!((book.best_bid(), book.best_ask()), (None, None));
    for row in lab("orders.txt").lines().take(4) {
        apply(&mut book, parse(row).unwrap());
    }
    assert_eq!((book.best_bid(), book.best_ask()), (Some(99), Some(101)));
}

#[test]
fn bad_rows_stop_the_run() {
    for row in ["Z A", "L A S 102", "L A S 102 4 9", "L A Q 102 4", "L A S 102 0", "L A S 0 4",
                "L A S -5 4", "L A S 101.05 4", "M A B 5 4", "X"] {
        assert_eq!(run(&format!("L Q B 1 1\n{row}\n")), Err(format!("Bad row: {row}")));
    }
}

/// Thousands of made-up requests, checking after each one what must always be true.
#[test]
fn rules_hold_after_every_random_request() {
    let mut state = 1u64;
    let mut random = move |n: u64| {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (state >> 33) % n
    };
    for _ in 0..200 {
        let mut book = Book::default();
        let mut left: HashMap<String, u32> = HashMap::new(); // our own count per order
        for _ in 0..100 {
            let id = format!("o{}", random(120));
            let before = book.waiting().to_vec();
            if random(4) == 0 {
                match book.cancel(&id) {
                    Event::Cancel { qty, .. } => assert_eq!(left.insert(id, 0), Some(qty)),
                    _ => assert!(before.iter().all(|o| o.id != id)),
                }
            } else {
                let side = if random(2) == 0 { Side::Buy } else { Side::Sell };
                let limit = 95 + random(10) as u32;
                let kind = if random(5) == 0 { Kind::Market } else { Kind::Limit(limit) };
                let qty = 1 + random(9) as u32;
                let events = book.submit(&id, side, kind, qty);
                if left.contains_key(&id) {
                    assert_eq!(events, [Event::Reject { id }], "a used ID must be refused");
                    assert_eq!(book.waiting(), before);
                    continue;
                }
                left.insert(id.clone(), qty);
                for event in events {
                    match event {
                        Event::Fill { resting, price, qty, .. } => {
                            // the same number of shares off both; subtraction can't go below 0
                            *left.get_mut(&id).unwrap() -= qty;
                            *left.get_mut(&resting).unwrap() -= qty;
                            let maker = before.iter().find(|o| o.id == resting).unwrap();
                            assert_ne!(maker.side, side);
                            assert_eq!(maker.price, price);
                            if let Kind::Limit(_) = kind {
                                assert!(if side == Side::Buy { price <= limit } else { price >= limit });
                            }
                        }
                        Event::Rest { qty, .. } => assert_eq!(left[&id], qty),
                        Event::Expire { qty, .. } => {
                            assert_eq!(kind, Kind::Market);
                            assert_eq!(left.insert(id.clone(), 0), Some(qty));
                        }
                        other => panic!("unexpected {other:?}"),
                    }
                }
            }
            let ids: HashSet<&str> = book.waiting().iter().map(|o| o.id.as_str()).collect();
            assert_eq!(ids.len(), book.waiting().len(), "an ID appears twice");
            assert!(book.waiting().iter().all(|o| o.qty > 0 && left[&o.id] == o.qty));
            assert_eq!(left.values().filter(|q| **q > 0).count(), book.waiting().len());
            if let (Some(bid), Some(ask)) = (book.best_bid(), book.best_ask()) {
                assert!(bid < ask, "the book is crossed");
            }
        }
    }
}
