import json, os, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# Isolate runtime data BEFORE importing the app.
_RUNTIME = tempfile.mkdtemp(prefix="quizmaster-runtime-")
os.environ["QUIZMASTER_RUNTIME_DIR"] = _RUNTIME
os.environ.setdefault("SECRET_KEY", "test-only-secret")

from models.question import Question          # noqa: E402
from models.user import User, verify_password  # noqa: E402
import app as quiz_app                          # noqa: E402

class TestSeedData(unittest.TestCase):
    def test_seed_passwords_are_hashed(self):
        seed = json.loads((ROOT / "data/seed_users.json").read_text())
        for user in seed["users"]:
            self.assertTrue(user["password"].startswith(("scrypt:", "pbkdf2:")),
                            user["username"])

    def test_seed_questions_have_unique_options_and_valid_key(self):
        seed = json.loads((ROOT / "data/seed_quizzes.json").read_text())
        count = 0
        for quiz in seed["quizzes"]:
            for q in quiz["questions"]:
                count += 1
                self.assertEqual(len(q["options"]), len(set(q["options"])), q)
                self.assertIn(q["correct_answer"], q["options"])
        self.assertEqual(count, 50)

    def test_runtime_is_separate_from_seed(self):
        self.assertTrue((Path(_RUNTIME) / "users.json").exists())
        self.assertTrue((Path(_RUNTIME) / "quizzes.json").exists())
        self.assertNotEqual(str(Path(_RUNTIME)), str(ROOT / "data"))

class TestPasswords(unittest.TestCase):
    def test_new_passwords_stored_hashed(self):
        u = User("alice", "a@example.com", "placeholder")
        u.set_password("correct horse battery")
        self.assertTrue(u.password.startswith(("scrypt:", "pbkdf2:")))
        ok, upgrade = verify_password(u.password, "correct horse battery")
        self.assertTrue(ok); self.assertFalse(upgrade)

    def test_legacy_plaintext_upgrades_on_login(self):
        ok, upgrade = verify_password("old-plain", "old-plain")
        self.assertTrue(ok); self.assertTrue(upgrade)
        ok, _ = verify_password("old-plain", "wrong")
        self.assertFalse(ok)

class TestQuestionValidation(unittest.TestCase):
    def test_duplicate_options_rejected(self):
        with self.assertRaises(ValueError):
            Question("len()?", ["Returns length", "Returns length"], "Returns length")

    def test_answer_must_be_an_option(self):
        with self.assertRaises(ValueError):
            Question("2+2?", ["3", "5"], "4")

class TestRegistration(unittest.TestCase):
    def setUp(self):
        self.client = quiz_app.app.test_client()

    def test_public_registration_cannot_become_admin(self):
        r = self.client.post("/register", json={
            "username": "mallory", "email": "m@example.com",
            "password": "long-enough-1", "full_name": "Mallory",
            "is_admin": True, "role": "admin"})
        self.assertEqual(r.status_code, 200)
        stored = quiz_app.db.get_user("mallory")
        self.assertEqual(stored["role"], "user")
        self.assertTrue(stored["password"].startswith(("scrypt:", "pbkdf2:")))

    def test_short_password_rejected(self):
        r = self.client.post("/register", json={
            "username": "shorty", "email": "s@example.com", "password": "short"})
        self.assertEqual(r.status_code, 400)

    def test_demo_login_still_works(self):
        r = self.client.post("/login", json={
            "username": "student1", "password": "student123"})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.get_json()["success"])

if __name__ == "__main__":
    unittest.main()
