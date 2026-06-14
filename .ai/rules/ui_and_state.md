# UI and State Rules

## Frontend Architecture
* Keep components focused and composable.
* Avoid deeply nested component trees.
* Prefer explicit props over hidden shared state.
* Minimize state complexity.
* Avoid unnecessary frontend state management libraries.
* Keep rendering logic predictable and traceable.

## Code Style
* Use descriptive naming.
* Prefer readability over compactness.
* Avoid deeply nested logic.
* Prefer early returns.
* Keep files focused and reasonably small.
* Keep logic close to where it is used.
* Avoid unnecessary abstraction layers.
* Avoid speculative generalization.
* Avoid unnecessary wrappers and indirection.

## Frontend Design Skill (/frontend-design)

Create memorable frontend interfaces that feel intentionally designed, not generic. Use this skill when the task is to build or redesign a component, page, dashboard, landing screen, or app shell, and the user cares about visual quality, atmosphere, and polish.

### What This Skill Produces
- A working frontend implementation with a clear aesthetic point of view.
- Strong typography and spacing decisions.
- A cohesive color system and visual hierarchy.
- Thoughtful motion and interaction design.
- Production-ready, executable code.
- A result that avoids default AI-looking UI patterns.

### Core Approach
Before writing code, establish the design direction.
1. Identify the purpose of the interface.
2. Decide who uses it and what they need to feel or understand immediately.
3. Choose one bold aesthetic lane and commit to it.
4. Build the UI around that concept instead of mixing unrelated styles.
5. Implement real working code, not placeholders or mock behavior.

### Design Thinking Checklist
Clarify these before coding:
- Purpose: what problem does this interface solve?
- Audience: who will use it?
- Tone: what aesthetic should dominate?
- Constraints: framework, performance, accessibility, responsiveness.
- Differentiation: what memorable detail will people notice first?

Choose a specific direction when appropriate, such as: editorial, brutally minimal, luxury/refined, retro-futuristic, industrial/utilitarian, organic/natural, playful, brutalist/raw, or maximalist chaos.

### Implementation Rules
Use code that is production-grade, visually striking, responsive, accessible, and maintainable.

Prefer:
- distinctive typography with a real display/body pairing.
- CSS variables for theme consistency.
- layered backgrounds, gradients, textures, and depth when they fit the concept.
- meaningful page-load or section-load animation over scattered micro-interactions.
- asymmetry, overlap, or grid-breaking composition when it strengthens the design.
- one strong visual system over a compromise of several weak ones.

Avoid:
- Inter, Roboto, Arial, and generic system-font stacks unless the project already uses them.
- purple-on-white defaults and bland gradient clichés.
- cookie-cutter dashboard layouts.
- decorative motion with no purpose.
- pseudo-design that looks polished but does not actually work.

### Workflow
1. Read the request and nearby code.
2. Determine the smallest surface that controls the UI.
3. Decide on a bold, context-fit aesthetic.
4. Implement the layout, styling, and interactions.
5. Keep the change local unless adjacent code must be updated for consistency.
6. Validate the result with a build, lint, or focused test when available.
7. Fix any issues introduced by the change before finishing.

### Quality Checks
A frontend is complete when:
- it compiles or runs successfully.
- the layout works at common viewport sizes.
- the typography and spacing feel intentional.
- the palette is coherent.
- the interface has at least one memorable visual decision.
- there are no obvious unfinished states or placeholder elements.
