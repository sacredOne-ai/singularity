#include "book.hpp"

#include <algorithm>

std::vector<Event> Book::submit(const std::string& id, Side side, std::optional<int> limit,
                                int qty) {
    if (!seen_.insert(id).second) {
        return {{Event::Type::Reject, id, "", 0, 0}};
    }
    std::vector<Event> events;
    int left = qty;

    while (left > 0) {
        const auto position = best_against(side);
        if (!position) {
            break;
        }
        Order& resting = waiting_[*position];
        if (limit) {
            const bool acceptable =
                side == Side::Buy ? resting.price <= *limit : resting.price >= *limit;
            if (!acceptable) {
                break;
            }
        }
        const int size = std::min(left, resting.qty);
        // The waiting order set the price.
        events.push_back({Event::Type::Fill, id, resting.id, resting.price, size});
        left -= size;
        resting.qty -= size;
        if (resting.qty == 0) {
            remove(*position);  // `resting` must not be used after this
        }
    }

    if (left > 0 && limit) {
        waiting_.push_back({id, side, *limit, left});
        events.push_back({Event::Type::Rest, id, "", *limit, left});
    } else if (left > 0) {
        events.push_back({Event::Type::Expire, id, "", 0, left});
    }
    return events;
}

Event Book::cancel(const std::string& id) {
    for (std::size_t i = 0; i < waiting_.size(); ++i) {
        if (waiting_[i].id == id) {
            const int left = waiting_[i].qty;
            remove(i);
            return {Event::Type::Cancel, id, "", 0, left};
        }
    }
    return {Event::Type::Reject, id, "", 0, 0};
}

std::optional<int> Book::best_bid() const {
    const auto position = best_against(Side::Sell);
    return position ? std::optional<int>(waiting_[*position].price) : std::nullopt;
}

std::optional<int> Book::best_ask() const {
    const auto position = best_against(Side::Buy);
    return position ? std::optional<int>(waiting_[*position].price) : std::nullopt;
}

std::optional<std::size_t> Book::best_against(Side side) const {
    std::optional<std::size_t> best;
    for (std::size_t i = 0; i < waiting_.size(); ++i) {
        if (waiting_[i].side == side) {
            continue;
        }
        // Strictly better only: on a tie the earlier arrival stays.
        if (!best || (side == Side::Buy ? waiting_[i].price < waiting_[*best].price
                                        : waiting_[i].price > waiting_[*best].price)) {
            best = i;
        }
    }
    return best;
}

void Book::remove(std::size_t position) {
    // erase closes the gap and keeps everyone else in order.
    waiting_.erase(waiting_.begin() + static_cast<std::ptrdiff_t>(position));
}
