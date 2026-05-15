# Engineering and AI Collaboration Instructions

This repository operates on a modular instruction architecture. This file is the orchestration layer.

## Operational Workflow

1. **Initialize**: At the start of every session, read `.ai/memory/active_context.md`. If the context is stale or unrelated to the current user prompt, explicitly clear it.
2. **Route Context**: Determine which domain rules apply to your task and read them:
   - Modifying system architecture or refactoring: `.ai/rules/architecture.md`
   - Modifying Python backend or data flow: `.ai/rules/api_and_data_flow.md`
   - Modifying frontend components or state: `.ai/rules/ui_and_state.md`
   - Writing tests or debugging: `.ai/rules/testing_and_artifacts.md`
3. **Inspect the Source**: The implementation codebase is the authoritative source of truth. Always inspect existing code directly before making changes.
4. **Execute**: Perform the task deterministically and follow all loaded rules.
5. **Finalize**: 
   - Clear `.ai/memory/active_context.md`.
   - Only update persistent memory (`.ai/memory/domain_knowledge/`) if a fundamental architectural invariant or subsystem edge-case was discovered. Keep this memory extremely tiny and curated.
   - For durable architectural decisions, record an ADR in `docs/adr/`.

## AI Assistant Behavioral Rules

* Prioritize correctness over sophistication.
* Do not invent fake APIs or infrastructure.
* Do not fabricate package capabilities.
* Preserve existing project conventions.
* Prefer extending current patterns over introducing new paradigms.
* Keep generated code production-usable.
* Ensure generated code integrates cleanly into the repository.
* Ask clarifying questions instead of making architectural assumptions when uncertainty exists.

## Graphify Skill (/graphify)

When the user invokes `/graphify`, you MUST transform content into structured knowledge graph representations.
* Prioritize entity extraction, relationship mapping, semantic structure, and explicit graph topology.
* Avoid flattening graph-structured information into prose summaries.
* Generated graph structures should be deterministic, human-readable, minimally redundant, and easy to traverse.
* Do not fabricate entities or relationships.

## Frontend Design Skill (/frontend-design)

When the user invokes `/frontend-design` or requests UI creation:
* Load `.ai/rules/ui_and_state.md`.
* Apply premium aesthetics, modern typography, micro-animations, and dynamic interactions.
* Generate fully styled, functional components without using placeholders.
