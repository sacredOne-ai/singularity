# Order book

- **Owner:** Pavitra Kalola | **Validator:** [a different teammate]
- **Language and version:** Rust 1.85 or newer (written with 1.99.1), no packages
- **Run, from this folder:** `cargo run -q -p exchange --bin book`
- **Input:** `orders.txt` in the current folder, one row per event (L, M or X), in arrival order
- **Output:** REST, FILL, EXPIRE, CANCEL and REJECT lines, then OPEN for every order left, in arrival order
- **Limits:** one stock, whole-rupee prices, whole-share quantities. A malformed row stops the program
- **Design:** see [DESIGN.md](./DESIGN.md) | **Checks:** see [VALIDATION.md](./VALIDATION.md)

## Check it

    cargo run -q -p exchange --bin book > actual.txt
    diff actual.txt expected.txt

Nothing printed means they match. Run the same two commands inside each folder in `tests/`.

`cargo test -p exchange` runs all eight cases, checks `worksheet.csv` line by line, and checks the
rules in section 9 of the guide after each of 20,000 random requests.

## Code

| File | What it does |
|---|---|
| [`src/book.rs`](../src/book.rs) | The order book and matching rules |
| [`src/text.rs`](../src/text.rs) | Reads the rows, writes the output lines |
| [`src/bin/book.rs`](../src/bin/book.rs) | Opens `orders.txt` and prints the result |
