# Engineering and AI Collaboration Instructions

## Core Philosophy

Build systems that are:

* Simple
* Modular
* Readable
* Deterministic
* Inspectable
* Maintainable
* Easy to debug
* Easy to evolve

Optimize for long-term maintainability and operational clarity over novelty, abstraction, or architectural complexity.

Prefer practical engineering decisions over theoretical purity.

Every major part of the system should remain understandable to a single engineer directly reading the codebase.

---

# Engineering Principles

* Prefer explicit behavior over implicit magic.
* Prefer readability over terseness.
* Prefer composition over inheritance.
* Prefer deterministic logic over hidden automation.
* Keep cognitive load low.
* Minimize indirection.
* Avoid speculative abstraction.
* Avoid premature optimization.
* Keep dependencies intentional and minimal.
* Preserve traceability across the system.

---

# Architecture Rules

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

---

# Implementation Standards

* Generate complete working implementations.
* Do not generate placeholder TODO code.
* Do not generate fake stub logic.
* Do not simulate implementations with comments.
* Ensure all generated code is executable and testable.
* Keep functions focused and reasonably small.
* Prefer deterministic behavior.
* Avoid hidden side effects.
* Fail explicitly and predictably.
* Handle edge cases directly instead of obscuring them.

---

# Code Style

## General

* Use descriptive naming.
* Prefer readability over compactness.
* Avoid deeply nested logic.
* Prefer early returns.
* Keep files focused and reasonably small.
* Keep logic close to where it is used.
* Avoid unnecessary abstraction layers.
* Avoid speculative generalization.
* Avoid unnecessary wrappers and indirection.

## Python

* Prefer standard library solutions first.
* Use type hints where useful.
* Prefer dataclasses or Pydantic models over loose dictionaries.
* Avoid metaprogramming unless absolutely necessary.
* Avoid mutable global state.
* Keep imports explicit and organized.

## Frontend

* Keep components focused and composable.
* Avoid deeply nested component trees.
* Prefer explicit props over hidden shared state.
* Minimize state complexity.
* Avoid unnecessary frontend state management libraries.
* Keep rendering logic predictable and traceable.

---

# Dependency and Environment Management

## Python Environment

* Use `uv` as the default Python package and environment manager.
* Prefer:

  * `uv add`
  * `uv remove`
  * `uv sync`
  * `uv run`
* Avoid raw `pip install` unless explicitly requested.
* Keep dependencies declared in `pyproject.toml`.
* Keep `uv.lock` authoritative and reproducible.
* Do not introduce undeclared ad-hoc dependencies.
* Separate runtime and development dependencies correctly.

## Dependency Policy

* Prefer fewer dependencies.
* Avoid large frameworks unless justified.
* Avoid dependencies for trivial functionality.
* Prefer mature and well-maintained libraries.
* Remove unused dependencies promptly.

---

# Testing Standards

* Write tests for real behavior.
* Avoid meaningless snapshot tests.
* Prefer deterministic tests.
* Avoid excessive mocking.
* Test public behavior over implementation details.
* Keep tests isolated and readable.
* Ensure tests run successfully with:

```bash id="v9t2rk"
uv run pytest
```

* New functionality should include tests unless unnecessary.

---

# Error Handling

* Fail loudly and clearly.
* Surface actionable error messages.
* Avoid silent failure.
* Avoid swallowing exceptions.
* Log useful debugging context.
* Keep failure paths understandable.

---

# Performance Guidelines

* Prioritize correctness and clarity first.
* Optimize only after identifying real bottlenecks.
* Avoid premature caching.
* Avoid premature concurrency.
* Keep performance tradeoffs explicit and measurable.

---

# Comments and Documentation

## Comments

* Add comments only when logic is non-obvious.
* Do not explain obvious syntax.
* Avoid redundant comments.
* Prefer self-explanatory code first.

## Documentation

* Keep setup instructions accurate and reproducible.
* Keep architecture documentation aligned with implementation.
* Document non-obvious engineering decisions.
* Keep operational workflows explicit.

---

# Refactoring Rules

* Refactor incrementally.
* Avoid speculative rewrites.
* Preserve behavior unless intentionally changing it.
* Reduce complexity when modifying code.
* Remove dead code aggressively.
* Keep modules cohesive and traceable.

---

# AI Assistant Behavioral Rules

When generating code:

* Prioritize correctness over sophistication.
* Do not invent fake APIs or infrastructure.
* Do not fabricate package capabilities.
* Preserve existing project conventions.
* Prefer extending current patterns over introducing new paradigms.
* Keep generated code production-usable.
* Ensure generated code integrates cleanly into the repository.
* Ask clarifying questions instead of making architectural assumptions when uncertainty exists.

---

# Graphify Skill

## Purpose

Use the `graphify` skill to transform content into structured knowledge graph representations.

The skill should prioritize:

* Entity extraction
* Relationship mapping
* Semantic structure
* Explicit graph topology
* Deterministic graph construction
* Traceable transformations

Avoid flattening graph-structured information into prose summaries.

## Invocation Rules

When the user invokes:

```text id="g8r1mn"
/graphify
```

the assistant MUST invoke the `graphify` skill before performing additional reasoning or transformation.

## Graph Construction Principles

Prefer explicit extraction of:

* Entities
* Concepts
* Relationships
* Dependencies
* Hierarchies
* Temporal links
* Causal links
* Semantic references

Avoid speculative ontology generation or unsupported relationship inference.

## Reliability Standards

* Do not fabricate entities or relationships.
* Preserve semantic consistency.
* Preserve directional relationship clarity.
* Keep graph structures inspectable and reproducible.
* Keep uncertainty explicit when ambiguity exists.
* Preserve provenance where practical.

## Preferred Output Characteristics

Generated graph structures should be:

* Human-readable
* Deterministic
* Inspectable
* Minimally redundant
* Easy to traverse
* Easy to debug
* Semantically grounded

Focus on structural correctness and semantic utility over visual complexity.
