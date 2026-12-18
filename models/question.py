import uuid

class Question:
    DIFFICULTY_LEVELS = {
        "easy": 1,
        "medium": 2,
        "hard": 3
    }

    def __init__(self, question_text, options, correct_answer, 
                 explanation="", difficulty="medium", topic="general", points=1):
        options = list(options or [])
        if len(options) < 2:
            raise ValueError("a question needs at least two options")
        if len(set(map(str, options))) != len(options):
            raise ValueError(f"duplicate options for question: {question_text!r}")
        if correct_answer not in options:
            raise ValueError(
                f"correct_answer {correct_answer!r} is not one of the options")
        self.id = str(uuid.uuid4())[:8]
        self.question_text = question_text
        self.options = options
        self.correct_answer = correct_answer
        self.explanation = explanation
        self.difficulty = difficulty
        self.topic = topic
        self.points = points
        self._times_attempted = 0
        self._times_correct = 0

    @property
    def success_rate(self):
        if self._times_attempted == 0:
            return 0
        return round((self._times_correct / self._times_attempted) * 100, 1)

    def record_attempt(self, is_correct):
        self._times_attempted += 1
        if is_correct:
            self._times_correct += 1

    def is_correct_answer(self, answer):
        return str(answer).strip().lower() == str(self.correct_answer).strip().lower()

    def get_shuffled_options(self):
        import random
        options_copy = self.options.copy()
        random.shuffle(options_copy)
        return options_copy

    def to_dict(self):
        return {
            "id": self.id,
            "question_text": self.question_text,
            "options": self.options,
            "correct_answer": self.correct_answer,
            "explanation": self.explanation,
            "difficulty": self.difficulty,
            "topic": self.topic,
            "points": self.points,
            "times_attempted": self._times_attempted,
            "times_correct": self._times_correct,
            "success_rate": self.success_rate
        }

    @classmethod
    def from_dict(cls, data):
        q = cls(
            question_text=data["question_text"],
            options=data["options"],
            correct_answer=data["correct_answer"],
            explanation=data.get("explanation", ""),
            difficulty=data.get("difficulty", "medium"),
            topic=data.get("topic", "general"),
            points=data.get("points", 1)
        )
        q.id = data.get("id", q.id)
        q._times_attempted = data.get("times_attempted", 0)
        q._times_correct = data.get("times_correct", 0)
        return q

    def __str__(self):
        return f"Q({self.id}: {self.question_text[:30]}... [{self.difficulty}])"

    def __repr__(self):
        return self.__str__()
