cmake_minimum_required(VERSION 3.20)
project(exchange CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Debug)
endif()
if(NOT MSVC)
  add_compile_options(-Wall -Wextra -Wpedantic -Wconversion -Wshadow)
endif()

# Off by default because some machines lack the runtime libraries. CI turns it on.
option(SANITIZE "Stop on memory errors and undefined behaviour" OFF)
if(SANITIZE)
  add_compile_options(-fsanitize=address,undefined -fno-sanitize-recover=all)
  add_link_options(-fsanitize=address,undefined)
endif()

# The matching rules and the text format; Week 2's network code will use book.cpp too.
add_library(engine src/book.cpp src/text.cpp)
target_include_directories(engine PUBLIC src)

add_executable(book src/main.cpp)
target_link_libraries(book engine)

enable_testing()
add_executable(week1_lab_test tests/week1_lab_test.cpp)
target_link_libraries(week1_lab_test engine)
foreach(name IN ITEMS cases worksheet best_prices bad_rows random_rules)
  add_test(NAME ${name} COMMAND week1_lab_test ${name} ${CMAKE_CURRENT_SOURCE_DIR}/week1_lab)
endforeach()
