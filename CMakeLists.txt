cmake_minimum_required(VERSION 3.18)
project(koapblick_core LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# 1. Hitta Python i venv
find_package(Python 3 COMPONENTS Interpreter Development REQUIRED)

# 2. Hämta include-sökvägar direkt från pybind11
execute_process(
    COMMAND "${Python_EXECUTABLE}" -c "import pybind11; print(pybind11.get_include())"
    OUTPUT_VARIABLE PYBIND11_INCLUDE_DIR
    OUTPUT_STRIP_TRAILING_WHITESPACE
)

# 3. Skapa Python-modulen
add_library(koapblick_core MODULE bindings.cpp)

# 4. Inkludera mappar och länkar
target_include_directories(koapblick_core PRIVATE ${PYBIND11_INCLUDE_DIR} ${Python_INCLUDE_DIRS})
target_link_libraries(koapblick_core PRIVATE Python::Module)

# 5. Tvinga fram korrekt tillägg (.so) och ta bort "lib"-prefixet
set_target_properties(koapblick_core PROPERTIES
    PREFIX ""
    SUFFIX ".so"
)

# Prestandaflaggor
if(MSVC)
    target_compile_options(koapblick_core PRIVATE /O2 /std:c++20)
else()
    target_compile_options(koapblick_core PRIVATE -O3 -march=native -std=c++20)
endif()