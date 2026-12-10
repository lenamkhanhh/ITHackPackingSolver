# Inject only a new executable; upstream source/library remains byte-identical.
add_executable(PackingSolver_warm_runner "${CMAKE_CURRENT_LIST_DIR}/warm_runner.cpp")
target_include_directories(PackingSolver_warm_runner PRIVATE "${PROJECT_SOURCE_DIR}/src")
target_link_libraries(PackingSolver_warm_runner PRIVATE PackingSolver_irregular)
set_target_properties(PackingSolver_warm_runner PROPERTIES CXX_STANDARD 14 RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")
