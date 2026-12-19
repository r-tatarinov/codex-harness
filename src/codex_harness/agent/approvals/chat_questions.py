import json
from collections.abc import Iterator
from contextlib import contextmanager


class ChatQuestions:
    OPEN = "<send_user_message_question_reply>"
    CLOSE = "</send_user_message_question_reply>"
    TOOL = "request_user_input_async"

    def __init__(self) -> None:
        self.pending: dict[str, dict[str, dict]] = {}
        self.answered: set[tuple[str, int]] = set()
        self.sending: set[str] = set()

    def observe(self, item: dict) -> bool:
        if item["type"] == "userMessage":
            return self._read_reply(item)
        if item.get("delivery") != "async" or not item.get("questions"):
            return False
        key = item["id"]
        questions = {
            str(index): question
            for index, question in enumerate(item["questions"])
            if (key, index) not in self.answered
        }
        if not questions or questions == self.pending.get(key):
            return False
        self.pending[key] = questions
        return True

    def _read_reply(self, item: dict) -> bool:
        text = item["text"].strip()
        if text.startswith("# Context from my IDE setup:\n"):
            text = text.rpartition("\n## My request for Codex:\n")[2].strip()
        if not text.startswith(self.OPEN) or not text.endswith(self.CLOSE):
            return False
        try:
            body = json.loads(text[len(self.OPEN) : -len(self.CLOSE)])
            records = body if isinstance(body, list) else [body]
            replies = [self._decode(record) for record in records]
        except (ValueError, KeyError, TypeError, RecursionError):
            return False
        if not replies:
            return False
        for key, index, _ in replies:
            self._resolve(key, index)
        item["text"] = "\n\n".join(display for _, _, display in replies)
        return True

    def _decode(self, record: dict) -> tuple[str, int, str]:
        identity = json.loads(record["questionItemId"])
        if not isinstance(identity, list):
            raise TypeError("Invalid question identity")
        tool, key, index = identity
        if tool != self.TOOL or not isinstance(key, str) or type(index) is not int:
            raise ValueError("Invalid question identity")
        return key, index, record["question"] + "\n" + record["answer"]

    @contextmanager
    def reply(self, key: str, answers: dict[str, str]) -> Iterator[str]:
        questions = self.pending.get(key)
        if not questions or key in self.sending:
            raise ValueError("Question already answered or unavailable")
        if answers.keys() != questions.keys() or not all(
            a.strip() for a in answers.values()
        ):
            raise ValueError("Answer every question")
        records = [
            {
                "questionItemId": json.dumps(
                    [self.TOOL, key, int(index)], separators=(",", ":")
                ),
                "question": self._title(question["title"]),
                "answer": answers[index],
            }
            for index, question in questions.items()
        ]
        self.sending.add(key)
        try:
            yield f"{self.OPEN}\n{json.dumps(records, ensure_ascii=False)}\n{self.CLOSE}"
            for index in answers:
                self._resolve(key, int(index))
        finally:
            self.sending.remove(key)

    def _resolve(self, key: str, index: int) -> None:
        self.answered.add((key, index))
        questions = self.pending.get(key)
        if questions:
            questions.pop(str(index), None)
            if not questions:
                del self.pending[key]

    @staticmethod
    def _title(text: str) -> str:
        title = text.encode()[:512].decode(errors="ignore")
        return title.replace("\n", " ").replace("\r", " ")
