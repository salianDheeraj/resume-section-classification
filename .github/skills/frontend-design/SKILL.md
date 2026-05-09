---
name: frontend-design
description: "Create distinctive, production-grade frontend interfaces with bold aesthetic direction. Use when Copilot Chat is asked to build web components, pages, or applications, especially React, Next.js, Vue, or plain HTML/CSS frontends that need polished visual design and strong taste."
trigger: /frontend-design
license: Complete terms in LICENSE.txt
---

# /frontend-design

Create memorable frontend interfaces that feel intentionally designed, not generic. Use this skill when the task is to build or redesign a component, page, dashboard, landing screen, or app shell, and the user cares about visual quality, atmosphere, and polish.

## What This Skill Produces

A working frontend implementation with:
- A clear aesthetic point of view
- Strong typography and spacing decisions
- A cohesive color system and visual hierarchy
- Thoughtful motion and interaction design
- Production-ready, executable code
- A result that avoids default AI-looking UI patterns

## Core Approach

Before writing code, establish the design direction.

1. Identify the purpose of the interface.
2. Decide who uses it and what they need to feel or understand immediately.
3. Choose one bold aesthetic lane and commit to it.
4. Build the UI around that concept instead of mixing unrelated styles.
5. Implement real working code, not placeholders or mock behavior.

## Design Thinking Checklist

Clarify these before coding:
- Purpose: what problem does this interface solve?
- Audience: who will use it?
- Tone: what aesthetic should dominate?
- Constraints: framework, performance, accessibility, responsiveness.
- Differentiation: what memorable detail will people notice first?

Choose a specific direction when appropriate, such as:
- editorial or magazine-like
- brutally minimal
- luxury/refined
- retro-futuristic
- industrial/utilitarian
- art deco/geometric
- organic/natural
- playful/toy-like
- brutalist/raw
- maximalist chaos

## Implementation Rules

Use code that is:
- production-grade and functional
- visually striking and cohesive
- grounded in the project’s real framework and component structure
- responsive on desktop and mobile
- accessible by default
- maintainable and easy to inspect

Prefer:
- distinctive typography with a real display/body pairing
- CSS variables for theme consistency
- layered backgrounds, gradients, textures, and depth when they fit the concept
- meaningful page-load or section-load animation over scattered micro-interactions
- asymmetry, overlap, or grid-breaking composition when it strengthens the design
- one strong visual system over a compromise of several weak ones

Avoid:
- Inter, Roboto, Arial, and generic system-font stacks unless the project already uses them
- purple-on-white defaults and bland gradient clichés
- cookie-cutter dashboard layouts
- decorative motion with no purpose
- pseudo-design that looks polished but does not actually work

## Workflow

1. Read the request and nearby code.
2. Determine the smallest surface that controls the UI.
3. Decide on a bold, context-fit aesthetic.
4. Implement the layout, styling, and interactions.
5. Keep the change local unless adjacent code must be updated for consistency.
6. Validate the result with a build, lint, or focused test when available.
7. Fix any issues introduced by the change before finishing.

## Decision Points

When the task is ambiguous, decide:
- If the user wants a redesign or a full rebuild.
- If the project should preserve an existing design system or break away from it.
- If the best outcome is maximalist, refined minimal, or another clearly defined visual mode.
- If the implementation should stay inside the existing component tree or add a new shell.

If the user has not specified enough context, ask only the minimum question needed to unblock the design, usually about:
- scope
- audience
- aesthetic direction
- framework constraints

## Quality Checks

A frontend is complete when:
- it compiles or runs successfully
- the layout works at common viewport sizes
- the typography and spacing feel intentional
- the palette is coherent
- the interface has at least one memorable visual decision
- the code matches the project’s conventions
- there are no obvious unfinished states or placeholder elements

## Output Standard

When you finish, summarize:
- the aesthetic direction chosen
- the main user-facing change
- any validation you ran
- any follow-up needed if a constraint limited the implementation
