#include "text.hpp"

#include <charconv>
#include <sstream>
#include <stdexcept>
#include <system_error>

namespace {

// A whole number above zero, with nothing before or after it.
std::optional<int> above_zero(const std::string& text) {
    int value = 0;
    const char* end = text.data() + text.size();
    const auto [stopped, error] = std::from_chars(text.data(), end, value);
    if (error != std::errc() || stopped != end || value <= 0) {
        return std::nullopt;
    }
    return value;
}

}  // namespace

Request parse(const std::string& row) {
    std::istringstream stream(row);
    std::vector<std::string> fields;
    for (std::string field; stream >> field;) {
        fields.push_back(field);
    }

    Request request;
    if (fields.size() == 2 && fields[0] == "X") {
        request.cancel = true;
        request.id = fields[1];
        return request;
    }
    if (fields.size() == 5 && (fields[0] == "L" || fields[0] == "M") &&
        (fields[2] == "B" || fields[2] == "S")) {
        request.id = fields[1];
        request.side = fields[2] == "B" ? Side::Buy : Side::Sell;
        const auto qty = above_zero(fields[4]);
        // A market order has no price; its 0 is only a placeholder.
        const bool market = fields[0] == "M";
        if (!market) {
            request.limit = above_zero(fields[3]);
        }
        if (qty && (market ? fields[3] == "0" : request.limit.has_value())) {
            request.qty = *qty;
            return request;
        }
    }
    throw std::runtime_error("Bad row: " + row);
}

std::vector<Event> apply(Book& book, const Request& request) {
    if (request.cancel) {
        return {book.cancel(request.id)};
    }
    return book.submit(request.id, request.side, request.limit, request.qty);
}

std::string to_text(const Event& e) {
    const std::string price = std::to_string(e.price);
    const std::string qty = std::to_string(e.qty);
    switch (e.type) {
        case Event::Type::Rest: return "REST " + e.id + " " + price + " " + qty;
        case Event::Type::Fill: return "FILL " + e.id + " " + e.resting + " " + price + " " + qty;
        case Event::Type::Expire: return "EXPIRE " + e.id + " " + qty;
        case Event::Type::Cancel: return "CANCEL " + e.id + " " + qty;
        case Event::Type::Reject: return "REJECT " + e.id;
    }
    throw std::logic_error("unknown event type");
}

std::string run(const std::string& input) {
    const std::string bom = "\xEF\xBB\xBF";  // some Windows editors start a file with this
    std::istringstream lines(input.rfind(bom, 0) == 0 ? input.substr(bom.size()) : input);
    std::vector<Request> requests;
    for (std::string row; std::getline(lines, row);) {
        if (!row.empty() && row.back() == '\r') {
            row.pop_back();
        }
        if (row.find_first_not_of(" \t") != std::string::npos) {
            requests.push_back(parse(row));
        }
    }

    Book book;
    std::string out;
    for (const Request& request : requests) {
        for (const Event& event : apply(book, request)) {
            out += to_text(event) + "\n";
        }
    }
    for (const Order& o : book.waiting()) {
        out += "OPEN " + o.id + (o.side == Side::Buy ? " B " : " S ") + std::to_string(o.price) +
               " " + std::to_string(o.qty) + "\n";
    }
    return out;
}
