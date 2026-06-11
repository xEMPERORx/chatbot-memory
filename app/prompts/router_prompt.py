ROUTER_PROMPT = """Analyze the following user message and determine which memory systems to query.

Return ONLY valid JSON with these boolean fields:
- needs_facts: true if the message references personal info about the user (name, preferences, background)
- needs_semantic: true if the message asks about a topic, concept, or past knowledge
- needs_episodes: true if the message references past conversations ("last time", "earlier", "before")
- is_new_info: true if the user is sharing new personal information about themselves

Examples:
- "what is recursion" → {{"needs_facts": false, "needs_semantic": true, "needs_episodes": false, "is_new_info": false}}
- "my name is Arjun" → {{"needs_facts": false, "needs_semantic": false, "needs_episodes": false, "is_new_info": true}}
- "what did we talk about last time" → {{"needs_facts": false, "needs_semantic": false, "needs_episodes": true, "is_new_info": false}}
- "help me with my project" → {{"needs_facts": true, "needs_semantic": true, "needs_episodes": false, "is_new_info": false}}
- "what is 5 times 9" → {{"needs_facts": false, "needs_semantic": false, "needs_episodes": false, "is_new_info": false}}

User message: {message}

Return ONLY the JSON object, no markdown, no explanation."""
