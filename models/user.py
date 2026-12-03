import json
import uuid

from werkzeug.security import generate_password_hash, check_password_hash


def verify_password(stored, provided):
    """Check a password against a stored hash (or legacy plaintext).

    Returns (ok, needs_upgrade): needs_upgrade is True when the stored
    value was legacy plaintext and should be re-hashed on login.
    """
    if not stored:
        return False, False
    if stored.startswith(("scrypt:", "pbkdf2:")):
        return check_password_hash(stored, provided), False
    return stored == provided, stored == provided
from datetime import datetime

class User:
    def __init__(self, username, email, password, full_name=""):
        self.id = str(uuid.uuid4())[:8]
        self.username = username
        self.email = email
        self.password = password
        self.full_name = full_name
        self.role = "user"
        self.created_at = datetime.now().isoformat()
        self.is_active = True
        self._quiz_attempts = []
        self._assigned_quizzes = []
        self.total_score = 0
        self.rank = "Beginner"
        self.avatar = "fa-solid fa-user"

    def set_password(self, plain_password):
        """Hash and store a new password (Werkzeug scrypt)."""
        self.password = generate_password_hash(plain_password)

    @property
    def quiz_attempts(self):
        return self._quiz_attempts.copy()

    @property
    def assigned_quizzes(self):
        return self._assigned_quizzes.copy()

    def add_attempt(self, attempt_data):
        self._quiz_attempts.append(attempt_data)
        self._update_rank()
        self._update_total_score()
        return True

    def assign_quiz(self, quiz_id):
        if quiz_id not in self._assigned_quizzes:
            self._assigned_quizzes.append(quiz_id)
            return True
        return False

    def remove_assigned_quiz(self, quiz_id):
        if quiz_id in self._assigned_quizzes:
            self._assigned_quizzes.remove(quiz_id)
            return True
        return False

    def _update_total_score(self):
        self.total_score = sum(a.get("score", 0) for a in self._quiz_attempts)

    def _update_rank(self):
        if len(self._quiz_attempts) == 0:
            self.rank = "Beginner"
        else:
            avg_score = sum(a.get("percentage", 0) for a in self._quiz_attempts) / len(self._quiz_attempts)
            if avg_score >= 90:
                self.rank = "Grandmaster"
                self.avatar = "fa-solid fa-crown"
            elif avg_score >= 80:
                self.rank = "Diamond"
                self.avatar = "fa-solid fa-gem"
            elif avg_score >= 70:
                self.rank = "Gold"
                self.avatar = "fa-solid fa-medal"
            elif avg_score >= 60:
                self.rank = "Silver"
                self.avatar = "fa-solid fa-medal"
            else:
                self.rank = "Bronze"
                self.avatar = "fa-solid fa-medal"

    def get_stats(self):
        if not self._quiz_attempts:
            return {
                "total_attempts": 0,
                "average_score": 0,
                "highest_score": 0,
                "total_score": 0,
                "rank": self.rank,
                "avatar": self.avatar
            }

        scores = [a.get("score", 0) for a in self._quiz_attempts]
        percentages = [a.get("percentage", 0) for a in self._quiz_attempts]

        return {
            "total_attempts": len(self._quiz_attempts),
            "average_score": round(sum(percentages) / len(percentages), 1),
            "highest_score": max(percentages),
            "total_score": self.total_score,
            "rank": self.rank,
            "avatar": self.avatar
        }

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "password": self.password,
            "full_name": self.full_name,
            "role": self.role,
            "created_at": self.created_at,
            "is_active": self.is_active,
            "quiz_attempts": self._quiz_attempts,
            "assigned_quizzes": self._assigned_quizzes,
            "total_score": self.total_score,
            "rank": self.rank,
            "avatar": self.avatar
        }

    @classmethod
    def from_dict(cls, data):
        user = cls(
            username=data["username"],
            email=data["email"],
            password=data["password"],
            full_name=data.get("full_name", "")
        )
        user.id = data.get("id", user.id)
        user.role = data.get("role", "user")
        user.created_at = data.get("created_at", datetime.now().isoformat())
        user.is_active = data.get("is_active", True)
        user._quiz_attempts = data.get("quiz_attempts", [])
        user._assigned_quizzes = data.get("assigned_quizzes", [])
        user.total_score = data.get("total_score", 0)
        user.rank = data.get("rank", "Beginner")
        user.avatar = data.get("avatar", "fa-solid fa-user")
        return user

    def __str__(self):
        return f"User({self.username} | {self.rank})"

    def __repr__(self):
        return self.__str__()
