// Week 1, Guide 02: the lab's cases, the worksheet, and the rules in section 9.
// Run through ctest, which passes a test name and the week1_lab folder.
#include <algorithm>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <iterator>
#include <map>
#include <random>
#include <set>
#include <sstream>
#include <stdexcept>

#include "text.hpp"

// Unlike assert, this also works in release builds.
#define CHECK(condition)                                                              \
    do {                                                                              \
        if (!(condition)) {                                                           \
            std::cerr << __FILE__ << ":" << __LINE__ << ": " << #condition << "\n";   \
            std::exit(1);                                                             \
        }                                                                             \
    } while (false)

using Type = Event::Type;

std::string lab;

std::string read(const std::string& name) {
    std::ifstream file(lab + "/" + name);
    if (!file) {
        std::cerr << "cannot open " << lab << "/" << name << "\n";
        std::exit(1);
    }
    return {std::istreambuf_iterator<char>(file), {}};
}

std::vector<std::string> split(const std::string& text, char separator) {
    std::vector<std::string> parts;
    std::istringstream stream(text);
    for (std::string part; std::getline(stream, part, separator);) {
        parts.push_back(part);
    }
    return parts;
}

void cases() {
    for (const std::string folder : {".", "tests/empty", "tests/no_cross", "tests/fifo",
                                     "tests/levels", "tests/cancel", "tests/sweep",
                                     "tests/my_test"}) {
        std::cout << folder << "\n";
        CHECK(run(read(folder + "/orders.txt")) == read(folder + "/expected.txt"));
    }
}

// "B:3 C:5 A:4": one side, best first, or "-" when empty.
std::string side_text(const Book& book, Side side) {
    std::vector<Order> orders;
    std::copy_if(book.waiting().begin(), book.waiting().end(), std::back_inserter(orders),
                 [&](const Order& o) { return o.side == side; });
    // A stable sort, so ties stay in arrival order.
    std::stable_sort(orders.begin(), orders.end(), [&](const Order& a, const Order& b) {
        return side == Side::Buy ? a.price > b.price : a.price < b.price;
    });
    std::string text;
    for (const Order& o : orders) {
        text += (text.empty() ? "" : " ") + o.id + ":" + std::to_string(o.qty);
    }
    return text.empty() ? "-" : text;
}

// The hand-worked sheet must agree with the program after every line.
void worksheet() {
    const auto orders = split(read("orders.txt"), '\n');
    const auto sheet = split(read("worksheet.csv"), '\n');
    CHECK(orders.size() == 10 && sheet.size() == 11);
    Book book;
    int traded = 0;
    for (std::size_t i = 0; i < orders.size(); ++i) {
        for (const Event& event : apply(book, parse(orders[i]))) {
            traded += event.type == Type::Fill ? event.qty : 0;
        }
        const auto cells = split(sheet[i + 1], ',');
        std::cout << "line " << i + 1 << "\n";
        CHECK(cells.size() == 6);
        CHECK(cells[1] == orders[i]);
        CHECK(cells[3] == side_text(book, Side::Buy));
        CHECK(cells[4] == side_text(book, Side::Sell));
        CHECK(cells[5] == std::to_string(traded));
    }
}

void best_prices() {
    Book book;
    CHECK(!book.best_bid() && !book.best_ask());
    const auto orders = split(read("orders.txt"), '\n');
    for (std::size_t i = 0; i < 4; ++i) {
        apply(book, parse(orders[i]));
    }
    CHECK(book.best_bid() == 99 && book.best_ask() == 101);
}

void bad_rows() {
    for (const std::string row :
         {"Z A", "L A S 102", "L A S 102 4 9", "L A Q 102 4", "L A S 102 0", "L A S 0 4",
          "L A S -5 4", "L A S 101.05 4", "L A S 99999999999 4", "M A B 5 4", "X"}) {
        std::string message;
        try {
            run("L Q B 1 1\n" + row + "\n");
        } catch (const std::runtime_error& error) {
            message = error.what();
        }
        CHECK(message == "Bad row: " + row);
    }
    // Windows line endings, a byte-order mark and blank lines are fine.
    CHECK(run("\xEF\xBB\xBFL A S 102 4\r\n\r\nX A\r\n") == "REST A 102 4\nCANCEL A 4\n");
}

bool same(const std::vector<Order>& a, const std::vector<Order>& b) {
    return std::equal(a.begin(), a.end(), b.begin(), b.end(), [](const Order& x, const Order& y) {
        return x.id == y.id && x.side == y.side && x.price == y.price && x.qty == y.qty;
    });
}

// Thousands of made-up requests, checking after each one what must always be true.
void random_rules() {
    std::mt19937 generator(1);
    const auto random = [&](unsigned n) { return static_cast<int>(generator() % n); };
    int fills = 0;
    for (int round = 0; round < 200; ++round) {
        Book book;
        std::map<std::string, int> left;  // our own count of shares for each order
        for (int step = 0; step < 100; ++step) {
            const std::string id = "o" + std::to_string(random(120));
            const std::vector<Order> before = book.waiting();
            if (random(4) == 0) {
                const Event event = book.cancel(id);
                if (event.type == Type::Cancel) {
                    CHECK(left.at(id) == event.qty);
                    left[id] = 0;
                } else {
                    CHECK(event.type == Type::Reject);
                    CHECK(left.count(id) == 0 || left[id] == 0);
                    CHECK(same(book.waiting(), before));
                }
            } else {
                const Side side = random(2) == 0 ? Side::Buy : Side::Sell;
                std::optional<int> limit;
                if (random(5) != 0) {
                    limit = 95 + random(10);
                }
                const int qty = 1 + random(9);
                const std::vector<Event> events = book.submit(id, side, limit, qty);
                if (left.count(id) != 0) {  // a used ID must be refused
                    CHECK(events.size() == 1 && events[0].type == Type::Reject);
                    CHECK(same(book.waiting(), before));
                    continue;
                }
                left[id] = qty;
                for (const Event& event : events) {
                    if (event.type == Type::Fill) {
                        ++fills;
                        // The same number of shares off both, and never more than either had.
                        CHECK(event.qty > 0);
                        CHECK((left[id] -= event.qty) >= 0);
                        CHECK((left.at(event.resting) -= event.qty) >= 0);
                        const auto maker =
                            std::find_if(before.begin(), before.end(),
                                         [&](const Order& o) { return o.id == event.resting; });
                        CHECK(maker != before.end() && maker->side != side);
                        CHECK(maker->price == event.price);
                        CHECK(!limit || (side == Side::Buy ? event.price <= *limit
                                                           : event.price >= *limit));
                    } else if (event.type == Type::Rest) {
                        CHECK(limit && left[id] == event.qty);
                    } else {
                        CHECK(event.type == Type::Expire && !limit && left[id] == event.qty);
                        left[id] = 0;
                    }
                }
            }
            std::set<std::string> ids;
            for (const Order& o : book.waiting()) {
                CHECK(ids.insert(o.id).second);  // no ID appears twice
                CHECK(o.qty > 0 && left.at(o.id) == o.qty);
            }
            const auto open = std::count_if(left.begin(), left.end(),
                                            [](const auto& entry) { return entry.second > 0; });
            CHECK(static_cast<std::size_t>(open) == ids.size());
            const auto bid = book.best_bid(), ask = book.best_ask();
            CHECK(!bid || !ask || *bid < *ask);  // otherwise they should have traded
        }
    }
    CHECK(fills > 1000);  // the test really did some trading
}

int main(int argc, char** argv) {
    const std::map<std::string, void (*)()> tests = {{"cases", cases},
                                                     {"worksheet", worksheet},
                                                     {"best_prices", best_prices},
                                                     {"bad_rows", bad_rows},
                                                     {"random_rules", random_rules}};
    if (argc != 3 || tests.count(argv[1]) == 0) {
        std::cerr << "usage: week1_lab_test NAME WEEK1_LAB_FOLDER\n";
        return 2;
    }
    lab = argv[2];
    tests.at(argv[1])();
}
