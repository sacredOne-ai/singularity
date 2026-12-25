# Order book

- **Owner:** Pavitra Kalola | **Validator:** [a different teammate]
- **Language and version:** C++17 (written with g++ 16.2.1), CMake 3.20 or newer, no libraries
- **Build, from this folder:** `cmake -S .. -B ../build && cmake --build ../build`
- **Run, from this folder:** `../build/book`
- **Input:** `orders.txt` in the current folder, one row per event (L, M or X), in arrival order
- **Output:** REST, FILL, EXPIRE, CANCEL and REJECT lines, then OPEN for every order left, in arrival order
- **Limits:** one stock, whole-rupee prices, whole-share quantities. A malformed row stops the program
- **Design:** see [DESIGN.md](./DESIGN.md) | **Checks:** see [VALIDATION.md](./VALIDATION.md)

## Check it

    ../build/book > actual.txt
    diff actual.txt expected.txt

Nothing printed means they match. Inside a folder in `tests/`, the program is
`../../../build/book`.

`ctest --test-dir ../build` runs all eight cases, checks `worksheet.csv` line by line, and checks the
rules in section 9 of the guide after each of 20,000 random requests.

## Code

| File | What it does |
|---|---|
| [`src/book.cpp`](../src/book.cpp), [`book.hpp`](../src/book.hpp) | The order book and matching rules |
| [`src/text.cpp`](../src/text.cpp), [`text.hpp`](../src/text.hpp) | Reads the rows, writes the output lines |
| [`src/main.cpp`](../src/main.cpp) | Opens `orders.txt` and prints the result |
