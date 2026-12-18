import uuid
import json
import os
import tempfile
import threading
from datetime import datetime
from .question import Question

class Quiz:
    def __init__(self, title, topic, difficulty="medium", questions=None, 
                 created_by="system", time_limit=30, description=""):
        self.id = str(uuid.uuid4())[:8]
        self.title = title
        self.topic = topic
        self.difficulty = difficulty
        self.questions = questions or []
        self.created_by = created_by
        self.time_limit = time_limit
        self.description = description
        self.created_at = datetime.now().isoformat()
        self.is_active = True
        self.total_points = sum(q.points for q in (questions or []))
        self._attempts_count = 0

    @property
    def question_count(self):
        return len(self.questions)

    @property
    def attempts_count(self):
        return self._attempts_count

    def add_question(self, question):
        if isinstance(question, Question):
            self.questions.append(question)
        else:
            self.questions.append(Question.from_dict(question))
        self.total_points = sum(q.points for q in self.questions)
        return True

    def remove_question(self, question_id):
        self.questions = [q for q in self.questions if q.id != question_id]
        self.total_points = sum(q.points for q in self.questions)
        return True

    def get_questions_for_attempt(self):
        import random
        questions_copy = self.questions.copy()
        random.shuffle(questions_copy)
        self._attempts_count += 1
        return questions_copy

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "topic": self.topic,
            "difficulty": self.difficulty,
            "questions": [q.to_dict() for q in self.questions],
            "created_by": self.created_by,
            "time_limit": self.time_limit,
            "description": self.description,
            "created_at": self.created_at,
            "is_active": self.is_active,
            "total_points": self.total_points,
            "question_count": self.question_count,
            "attempts_count": self._attempts_count
        }

    @classmethod
    def from_dict(cls, data):
        questions = [Question.from_dict(q) for q in data.get("questions", [])]
        quiz = cls(
            title=data["title"],
            topic=data["topic"],
            difficulty=data.get("difficulty", "medium"),
            questions=questions,
            created_by=data.get("created_by", "system"),
            time_limit=data.get("time_limit", 30),
            description=data.get("description", "")
        )
        quiz.id = data.get("id", quiz.id)
        quiz.created_at = data.get("created_at", datetime.now().isoformat())
        quiz.is_active = data.get("is_active", True)
        quiz._attempts_count = data.get("attempts_count", 0)
        return quiz

    def __str__(self):
        return f"Quiz({self.id}: {self.title} | {self.topic} | {self.difficulty})"

    def __repr__(self):
        return self.__str__()


class QuizManager:
    _instance = None

    def __new__(cls, filepath='data/quizzes.json'):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.filepath = filepath
            cls._instance._ensure_file()
            cls._instance._quizzes = []
            cls._instance._load_quizzes()
        return cls._instance

    def _ensure_file(self):
        os.makedirs(os.path.dirname(self.filepath), exist_ok=True)
        if not os.path.exists(self.filepath):
            self._save_data({"quizzes": []})

    def _load_data(self):
        with open(self.filepath, 'r') as f:
            return json.load(f)

    def _save_data(self, data):
        # Atomic replace: a crash mid-write cannot corrupt quizzes.json.
        directory = os.path.dirname(self.filepath) or '.'
        os.makedirs(directory, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=directory, suffix='.tmp')
        try:
            with os.fdopen(fd, 'w') as f:
                json.dump(data, f, indent=4)
            os.replace(tmp, self.filepath)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

    def _load_quizzes(self):
        data = self._load_data()
        self._quizzes = [Quiz.from_dict(q) for q in data["quizzes"]]

    def _save_quizzes(self):
        data = {"quizzes": [q.to_dict() for q in self._quizzes]}
        self._save_data(data)

    def create_quiz(self, title, topic, difficulty, questions, created_by, time_limit=30, description=""):
        quiz = Quiz(title, topic, difficulty, created_by=created_by, 
                   time_limit=time_limit, description=description)

        for q_data in questions:
            question = Question(
                question_text=q_data["question_text"],
                options=q_data["options"],
                correct_answer=q_data["correct_answer"],
                explanation=q_data.get("explanation", ""),
                difficulty=q_data.get("difficulty", difficulty),
                topic=topic,
                points=q_data.get("points", 1)
            )
            quiz.add_question(question)

        self._quizzes.append(quiz)
        self._save_quizzes()
        return quiz

    def get_all_quizzes(self):
        return [q.to_dict() for q in self._quizzes]

    def get_quiz(self, quiz_id):
        for quiz in self._quizzes:
            if quiz.id == quiz_id:
                return quiz
        return None

    def get_quizzes_by_topic(self, topic):
        return [q.to_dict() for q in self._quizzes if q.topic.lower() == topic.lower()]

    def get_quizzes_by_difficulty(self, difficulty):
        return [q.to_dict() for q in self._quizzes if q.difficulty == difficulty]

    def get_active_quizzes(self):
        return [q.to_dict() for q in self._quizzes if q.is_active]

    def delete_quiz(self, quiz_id):
        self._quizzes = [q for q in self._quizzes if q.id != quiz_id]
        self._save_quizzes()
        return True

    def update_quiz(self, quiz_id, updates):
        quiz = self.get_quiz(quiz_id)
        if quiz:
            for key, value in updates.items():
                if hasattr(quiz, key):
                    setattr(quiz, key, value)
            self._save_quizzes()
            return True
        return False

    def get_topics(self):
        return list(set(q.topic for q in self._quizzes))

    def get_difficulty_stats(self):
        stats = {"easy": 0, "medium": 0, "hard": 0}
        for q in self._quizzes:
            stats[q.difficulty] = stats.get(q.difficulty, 0) + 1
        return stats
