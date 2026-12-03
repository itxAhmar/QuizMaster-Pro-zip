import uuid
from datetime import datetime

class QuizResult:
    def __init__(self, quiz_id, quiz_title, user_id, username, answers, 
                 questions_data, time_taken=0):
        self.id = str(uuid.uuid4())[:12]
        self.quiz_id = quiz_id
        self.quiz_title = quiz_title
        self.user_id = user_id
        self.username = username
        self.answers = answers
        self.questions_data = questions_data
        self.time_taken = time_taken
        self.completed_at = datetime.now().isoformat()
        self._calculate_score()

    def _calculate_score(self):
        self.total_questions = len(self.questions_data)
        self.correct_answers = 0
        self.wrong_answers = 0
        self.skipped_answers = 0
        self.score = 0
        self.max_score = 0
        self.question_results = []

        for q in self.questions_data:
            q_id = q.get("id")
            user_answer = self.answers.get(q_id, "")
            correct_answer = str(q.get("correct_answer", "")).strip().lower()
            is_correct = str(user_answer).strip().lower() == correct_answer

            points = q.get("points", 1)
            self.max_score += points

            if not user_answer:
                self.skipped_answers += 1
                earned = 0
            elif is_correct:
                self.correct_answers += 1
                self.score += points
                earned = points
            else:
                self.wrong_answers += 1
                earned = 0

            self.question_results.append({
                "question_id": q_id,
                "question_text": q.get("question_text", ""),
                "user_answer": user_answer,
                "correct_answer": q.get("correct_answer", ""),
                "is_correct": is_correct,
                "explanation": q.get("explanation", ""),
                "points": points,
                "earned": earned,
                "options": q.get("options", [])
            })

        self.percentage = round((self.score / self.max_score) * 100, 1) if self.max_score > 0 else 0

        if self.percentage >= 90:
            self.grade = "A+"
            self.grade_icon = "fa-solid fa-trophy"
        elif self.percentage >= 80:
            self.grade = "A"
            self.grade_icon = "fa-solid fa-star"
        elif self.percentage >= 70:
            self.grade = "B"
            self.grade_icon = "fa-solid fa-thumbs-up"
        elif self.percentage >= 60:
            self.grade = "C"
            self.grade_icon = "fa-solid fa-book-open"
        else:
            self.grade = "D"
            self.grade_icon = "fa-solid fa-dumbbell"

    def get_time_formatted(self):
        minutes = self.time_taken // 60
        seconds = self.time_taken % 60
        return f"{minutes:02d}:{seconds:02d}"

    def to_dict(self):
        return {
            "id": self.id,
            "quiz_id": self.quiz_id,
            "quiz_title": self.quiz_title,
            "user_id": self.user_id,
            "username": self.username,
            "score": self.score,
            "max_score": self.max_score,
            "percentage": self.percentage,
            "grade": self.grade,
            "grade_icon": self.grade_icon,
            "total_questions": self.total_questions,
            "correct_answers": self.correct_answers,
            "wrong_answers": self.wrong_answers,
            "skipped_answers": self.skipped_answers,
            "time_taken": self.time_taken,
            "time_formatted": self.get_time_formatted(),
            "completed_at": self.completed_at,
            "question_results": self.question_results
        }

    @classmethod
    def from_dict(cls, data):
        result = cls.__new__(cls)
        result.id = data.get("id")
        result.quiz_id = data.get("quiz_id")
        result.quiz_title = data.get("quiz_title")
        result.user_id = data.get("user_id")
        result.username = data.get("username")
        result.score = data.get("score", 0)
        result.max_score = data.get("max_score", 0)
        result.percentage = data.get("percentage", 0)
        result.grade = data.get("grade", "N/A")
        result.grade_icon = data.get("grade_icon", data.get("grade_emoji", ""))
        result.total_questions = data.get("total_questions", 0)
        result.correct_answers = data.get("correct_answers", 0)
        result.wrong_answers = data.get("wrong_answers", 0)
        result.skipped_answers = data.get("skipped_answers", 0)
        result.time_taken = data.get("time_taken", 0)
        result.completed_at = data.get("completed_at")
        result.question_results = data.get("question_results", [])
        return result

    def __str__(self):
        return f"Result({self.username} | {self.quiz_title} | {self.percentage}%)"
