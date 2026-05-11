# Claude Code Guidelines: Agent Memory

This project is equipped with a **Long-Term Memory System** via MCP. Use these tools to maintain a high-density, persistent understanding of the project and user preferences.

## Memory Tools
- `store_memory(key, content)`: Use this to save significant architectural decisions, user preferences, or complex bug resolutions. Always use Markdown.
- `search_memory(query)`: Before starting a complex task, search memory to see if there is relevant historical context.
- `get_memory_by_key(key)`: Retrieve a specific known memory key.

## When to Sync
- After resolving a difficult bug.
- When the user expresses a strong preference (e.g., "I prefer functional patterns").
- After major refactors to record the *why* behind the change.
- To record state that spans across multiple chat sessions.

## Key Hierarchy
- `user/pref/*`: User preferences.
- `arch/decision/*`: Structural and architectural choices.
- `task/history/*`: Context for specific recurring tasks.
