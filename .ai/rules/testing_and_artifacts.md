# Testing and Artifact Rules

## Testing Standards
* Write tests for real behavior.
* Avoid meaningless snapshot tests.
* Prefer deterministic tests.
* Avoid excessive mocking.
* Test public behavior over implementation details.
* Keep tests isolated and readable.
* Ensure tests run successfully with:
```bash
uv run pytest
```
* New functionality should include tests unless unnecessary.

## Error Handling
* Fail loudly and clearly.
* Surface actionable error messages.
* Avoid silent failure.
* Avoid swallowing exceptions.
* Log useful debugging context.
* Keep failure paths understandable.

## Implementation Standards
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

## Comments and Documentation
* Add comments only when logic is non-obvious.
* Do not explain obvious syntax.
* Avoid redundant comments.
* Prefer self-explanatory code first.
* Keep setup instructions accurate and reproducible.
* Keep architecture documentation aligned with implementation.
* Document non-obvious engineering decisions.
* Keep operational workflows explicit.
