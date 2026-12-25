// The Week 1 text format: one request per input line, one event per output line.
#pragma once

#include <optional>
#include <string>
#include <vector>

#include "book.hpp"

struct Request {
    bool cancel = false;
    std::string id;
    Side side = Side::Buy;
    std::optional<int> limit;  // empty for a market order
    int qty = 0;
};

// Read one row: `L id B|S price qty`, `M id B|S 0 qty` or `X id`.
// Throws std::runtime_error("Bad row: ...") for anything else.
Request parse(const std::string& row);

std::vector<Event> apply(Book& book, const Request& request);

std::string to_text(const Event& event);

// Run a whole file. Every row is checked before any of them touches the book.
std::string run(const std::string& input);
