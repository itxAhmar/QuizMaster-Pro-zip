from .user import User

class Admin(User):
    def __init__(self, username, email, password, full_name=""):
        super().__init__(username, email, password, full_name)
        self.role = "admin"
        self.permissions = [
            "manage_quizzes",
            "manage_questions", 
            "manage_users",
            "assign_quizzes",
            "view_analytics",
            "delete_any_result"
        ]
        self._managed_quizzes = []

    @property
    def managed_quizzes(self):
        return self._managed_quizzes.copy()

    def to_dict(self):
        data = super().to_dict()
        data["permissions"] = self.permissions
        data["managed_quizzes"] = self._managed_quizzes
        return data

    @classmethod
    def from_dict(cls, data):
        admin = cls(
            username=data["username"],
            email=data["email"],
            password=data["password"],
            full_name=data.get("full_name", "")
        )
        admin.id = data.get("id")
        admin.created_at = data.get("created_at")
        admin._quiz_attempts = data.get("quiz_attempts", [])
        admin._assigned_quizzes = data.get("assigned_quizzes", [])
        admin.total_score = data.get("total_score", 0)
        admin.rank = data.get("rank", "Beginner")
        admin.avatar = data.get("avatar", "fa-solid fa-crown")
        admin._managed_quizzes = data.get("managed_quizzes", [])
        return admin

    def create_quiz(self, quiz_manager, title, topic, difficulty, questions, time_limit=30):
        quiz = quiz_manager.create_quiz(
            title=title,
            topic=topic,
            difficulty=difficulty,
            questions=questions,
            created_by=self.username,
            time_limit=time_limit
        )
        self._managed_quizzes.append(quiz.id)
        return quiz

    def delete_quiz(self, quiz_manager, quiz_id):
        return quiz_manager.delete_quiz(quiz_id)

    def assign_quiz_to_user(self, db_manager, quiz_id, username):
        user_data = db_manager.get_user(username)
        if not user_data:
            return False

        from .user import User
        user = User.from_dict(user_data)
        success = user.assign_quiz(quiz_id)
        if success:
            db_manager.save_user(user)
        return success

    def get_system_analytics(self, db_manager, quiz_manager):
        users = db_manager.get_all_users()
        quizzes = quiz_manager.get_all_quizzes()

        total_users = len([u for u in users if u.get("role") == "user"])
        total_admins = len([u for u in users if u.get("role") == "admin"])
        total_quizzes = len(quizzes)
        total_attempts = sum(len(u.get("quiz_attempts", [])) for u in users)

        all_percentages = []
        for u in users:
            for a in u.get("quiz_attempts", []):
                all_percentages.append(a.get("percentage", 0))

        avg_system_score = round(sum(all_percentages) / len(all_percentages), 1) if all_percentages else 0

        topic_counts = {}
        for quiz in quizzes:
            topic = quiz.get("topic", "Unknown")
            topic_counts[topic] = topic_counts.get(topic, 0) + 1

        diff_counts = {"easy": 0, "medium": 0, "hard": 0}
        for quiz in quizzes:
            diff = quiz.get("difficulty", "medium")
            diff_counts[diff] = diff_counts.get(diff, 0) + 1

        return {
            "total_users": total_users,
            "total_admins": total_admins,
            "total_quizzes": total_quizzes,
            "total_attempts": total_attempts,
            "average_system_score": avg_system_score,
            "topic_distribution": topic_counts,
            "difficulty_distribution": diff_counts,
            "top_performers": self._get_top_performers(users, 5)
        }

    def _get_top_performers(self, users, limit=5):
        user_scores = []
        for u in users:
            if u.get("role") == "user":
                attempts = u.get("quiz_attempts", [])
                if attempts:
                    avg = sum(a.get("percentage", 0) for a in attempts) / len(attempts)
                    user_scores.append({
                        "username": u["username"],
                        "full_name": u.get("full_name", u["username"]),
                        "avatar": u.get("avatar", "fa-solid fa-user"),
                        "rank": u.get("rank", "Beginner"),
                        "average_score": round(avg, 1),
                        "total_attempts": len(attempts)
                    })

        user_scores.sort(key=lambda x: x["average_score"], reverse=True)
        return user_scores[:limit]

    def __str__(self):
        return f"Admin({self.username})"
