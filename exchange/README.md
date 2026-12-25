# exchange

An order book and matching engine for one stock, with price-time priority. Written in C++17, no libraries.

- [`src/`](./src): the engine. The matching rules are in `book.cpp`, apart from any input or output
- [`week1_lab/`](./week1_lab): Week 1, Guide 02 hand-in: design, worksheet, test cases and validation log

Build and test from the repo root. You need a C++17 compiler and CMake 3.20 or newer:

    cmake -S exchange -B exchange/build
    cmake --build exchange/build
    ctest --test-dir exchange/build --output-on-failure

Add `-DSANITIZE=ON` to the first command to stop on memory errors, as CI does. On Fedora that needs
`sudo dnf install libasan libubsan`.
