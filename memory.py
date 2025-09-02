from typing import Dict, List

class Memory:
    """
    Simple in-memory store for chat history.
    Maps session_id -> list of {role, content} messages.
    """
    def __init__(self, max_messages: int = 20):
        self.data: Dict[str, List[Dict[str, str]]] = {}
        self.max_messages = max_messages

    def get(self, session_id: str) -> List[Dict[str, str]]:
        return self.data.setdefault(session_id, [])

    def add(self, session_id: str, role: str, content: str) -> None:
        history = self.get(session_id)
        history.append({"role": role, "content": content})
        # Keep tail N
        if len(history) > self.max_messages:
            self.data[session_id] = history[-self.max_messages:]
