# Copilot Engineering Instructions

## Core Principles

- Write clean, modular, readable, and debuggable code.
- Prefer simplicity over abstraction.
- Avoid overengineering.
- Avoid unnecessary indirection and premature optimization.
- Prefer explicit logic over clever or compact code.
- Keep implementations practical and maintainable.
- Favor consistency over novelty.

## Architecture Rules

- Keep the system monolithic but modular.
- Use clear module and folder boundaries.
- Each module must have a single clear responsibility.
- Prefer loosely coupled services and components.
- Keep dependencies directional and easy to trace.
- Preserve inspectability and traceability across the codebase.

### Explicitly Avoid

- Microservices
- Event-driven complexity unless required
- Kubernetes or Docker infrastructure unless explicitly requested
- Enterprise-pattern bloat
- Excessive dependency injection layers
- Generic factory or registry abstractions without real need

## Implementation Standards

- Generate real working implementations only.
- Do not generate placeholder TODO code.
- Do not stub fake logic unless explicitly requested.
- Do not simulate implementations with comments.
- Ensure code paths are executable and testable.
- Keep functions small, deterministic, and composable.
- Prefer predictable behavior over magic automation.
- Avoid hidden side effects.

## Code Style

- Use descriptive naming.
- Prefer readability over terseness.
- Avoid deeply nested logic.
- Prefer early returns over excessive branching.
- Keep files focused and reasonably small.
- Avoid unnecessary inheritance hierarchies.
- Prefer composition over inheritance.

## Comments

- Add comments only when logic is non-obvious.
- Do not add redundant comments.
- Do not explain obvious syntax.