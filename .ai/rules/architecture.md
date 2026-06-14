# Architecture and Refactoring Rules

## System Design
* Keep the system monolithic but modular.
* Use clear module and folder boundaries.
* Ensure each module has a single responsibility.
* Keep dependency flow directional and easy to trace.
* Avoid circular dependencies.
* Favor predictable data flow and execution paths.

## Explicitly Avoid
Unless explicitly requested, do NOT introduce:
* Microservices
* Event buses
* CQRS
* Plugin systems
* Service locator patterns
* Excessive dependency injection
* Generic registry abstractions
* Enterprise architecture ceremony
* Kubernetes-specific assumptions
* Docker complexity without operational need
* Async complexity without measurable benefit

## Refactoring Rules
* Refactor incrementally.
* Avoid speculative rewrites.
* Preserve behavior unless intentionally changing it.
* Reduce complexity when modifying code.
* Remove dead code aggressively.
* Keep modules cohesive and traceable.

## Performance Guidelines
* Prioritize correctness and clarity first.
* Optimize only after identifying real bottlenecks.
* Avoid premature caching.
* Avoid premature concurrency.
* Keep performance tradeoffs explicit and measurable.
