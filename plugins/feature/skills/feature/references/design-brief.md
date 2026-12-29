# Design: brief the screens

You prepare the Claude Design session. You do not draw the screens.

- **Read:** `requirements.md`, `stories.json`, `feasibility.json`, `docs/DESIGN.md`.
- **Write:** `flows.md`, the user flows.
- **Write:** `design-brief.md`: each screen by ID, its states, the stories it serves, and which existing components to use. A new component needs a reason. Ask for two or three versions of the most important screen first.
- **Write:** `screens.json`: `[{"id":"SC-01","states":["default","empty","loading","error","no-permission"],"stories":["S-01"]}]`. Only states that can happen. `[]` if no screen changes.
