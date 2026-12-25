// Week 1, Guide 02: run orders.txt from the current folder through the order book.
#include <exception>
#include <fstream>
#include <iostream>
#include <sstream>

#include "text.hpp"

int main() {
    std::ifstream file("orders.txt");
    if (!file) {
        std::cerr << "Missing orders.txt\n";
        return 1;
    }
    std::ostringstream input;
    input << file.rdbuf();
    try {
        std::cout << run(input.str());
    } catch (const std::exception& error) {
        std::cerr << error.what() << "\n";
        return 1;
    }
}
