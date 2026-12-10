// Thin integration with the pinned upstream API; no search/geometry changes.
#include "packingsolver/irregular/instance_builder.hpp"
#include "packingsolver/irregular/solution_builder.hpp"
#include "irregular/local_search.hpp"
#include <iostream>
#include <memory>
#include <random>

int main(int argc, char** argv) {
    try {
        if (argc != 7) throw std::invalid_argument("input certificate seconds seed initial-or-dash statistics");
        using namespace packingsolver::irregular;
        LocalSearchParameters parameters;
        parameters.timer.set_time_limit(std::stod(argv[3]));
        parameters.verbosity_level = 0;
        parameters.engine = LocalSearchEngine::DirectTrigonometry;
        InstanceBuilder builder;
        builder.read(argv[1]);
        const Instance instance = builder.build();
        std::unique_ptr<Solution> initial;
        if (std::string(argv[5]) != "-") {
            SolutionBuilder solution_builder(instance);
            solution_builder.read(argv[5]);
            initial.reset(new Solution(solution_builder.build()));
        }
        std::mt19937_64 generator(std::stoull(argv[4]));
        const auto output = local_search(instance, generator, initial.get(), parameters);
        output.solution_pool.best().write(argv[2]);
        output.write_json_output(argv[6]);
        std::cout << "{\"initial_items\":" << (initial ? initial->number_of_items() : 0)
                  << ",\"initial_supplied\":" << (initial ? "true" : "false")
                  << ",\"target_items\":" << instance.number_of_items()
                  << ",\"full\":" << (output.solution_pool.best().full() ? "true" : "false") << "}\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n'; return 1;
    }
}
