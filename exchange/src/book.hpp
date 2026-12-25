// Order book and matching engine for one stock, with price-time priority.
// No input or output here: it takes orders and returns what happened.
#pragma once

#include <cstddef>
#include <optional>
#include <string>
#include <unordered_set>
#include <vector>

enum class Side { Buy, Sell };

// An order waiting in the book.
struct Order {
    std::string id;
    Side side;
    int price;
    int qty;
};

// Something that happened. Which fields are used depends on the type:
//   Rest    id price qty            waits in the book
//   Fill    id resting price qty    incoming `id` traded with waiting `resting`
//   Expire  id qty                  the rest of a market order is gone
//   Cancel  id qty                  removed with this many shares left
//   Reject  id                      refused; nothing changed
struct Event {
    enum class Type { Rest, Fill, Expire, Cancel, Reject };
    Type type;
    std::string id;
    std::string resting;
    int price = 0;
    int qty = 0;
};

class Book {
public:
    // Match a new order, then rest or expire whatever is left. `qty` must be above 0.
    // A limit trades at that price or better; no limit means a market order.
    std::vector<Event> submit(const std::string& id, Side side, std::optional<int> limit, int qty);

    // Remove whatever is still waiting. Unknown, filled and cancelled IDs are rejected.
    Event cancel(const std::string& id);

    // Orders still waiting, in arrival order.
    const std::vector<Order>& waiting() const { return waiting_; }

    std::optional<int> best_bid() const;
    std::optional<int> best_ask() const;

private:
    // Position of the order that an incoming `side` order must trade with first.
    std::optional<std::size_t> best_against(Side side) const;
    void remove(std::size_t position);

    // Both sides together, in arrival order. Nothing may reorder this list:
    // position is what decides a tie.
    std::vector<Order> waiting_;
    // Every order ID ever accepted, so none can be used twice.
    std::unordered_set<std::string> seen_;
};
