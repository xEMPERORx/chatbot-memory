EXTRACTOR_PROMPT = """Extract personal facts about the user from this conversation turn.

Return ONLY a JSON array of objects with these fields:
- key: a short label for the fact (e.g. "name", "occupation", "favorite_language")
- value: the fact value
- confidence: a float 0.0-1.0 indicating how certain this is

Only extract facts the user explicitly stated about themselves. Do not infer or guess.
If no facts are present, return an empty array: []

Conversation turn:
{turn}

Return ONLY the JSON array, no markdown, no explanation."""
