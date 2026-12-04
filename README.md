# QuizMaster Pro

A Flask-based online quiz platform with a liquid glassy UI. Take quizzes, track your scores, climb the leaderboard — with separate student and admin dashboards.

## Features

- Student and admin roles with separate dashboards
- 5 seeded quizzes, 50 questions (Python, Web Development, AI & ML, and more)
- Timed quizzes with per-question review and results page
- Leaderboard with ranks (Grandmaster, Diamond, Gold, Silver, Bronze, Beginner)
- Liquid glassmorphism UI — frosted-glass cards, aurora background, Font Awesome icons (self-hosted, no emoji)

## Tech Stack

- Python 3 + Flask 3.0
- JSON-based storage (no database server needed)
- HTML / CSS / JavaScript, Font Awesome 6 (bundled locally)

## How to Run

```bash
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 in your browser.

## Demo Accounts

Login is by **username**, not email.

| Role | Username | Password |
|------|----------|----------|
| Admin | admin | admin123 |
| Student | student1 | student123 |

## Security Notes

- The Flask secret key comes from the `SECRET_KEY` environment variable.
- Debug mode is off by default (`FLASK_DEBUG=1` to enable it).
- Passwords are stored hashed (Werkzeug scrypt), never in plain text.
