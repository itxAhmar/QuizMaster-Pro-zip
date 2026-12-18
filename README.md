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
- JSON-based storage (no database server needed); seed data and runtime data are separate (see below)
- HTML / CSS / JavaScript, Font Awesome 6 (bundled locally)

## How to Run

**Windows**

```powershell
py -m pip install -r requirements.txt
py app.py
```

**Apple / macOS**

```bash
python3 -m pip install -r requirements.txt
python3 app.py
```

**Linux**

```bash
python3 -m pip install -r requirements.txt
python3 app.py
```

Then open http://127.0.0.1:5000 in your browser.

## Demo Accounts

Login is by **username**, not email.

| Role | Username | Password |
|------|----------|----------|
| Admin | admin | admin123 |
| Student | student1 | student123 |

## Data layout (seed vs runtime)

- `data/seed_users.json` / `data/seed_quizzes.json` — committed, read-only
  demo seed content (demo passwords are stored only as scrypt hashes).
- `data/runtime/users.json` / `data/runtime/quizzes.json` — created on first
  run by copying the seed files, then mutated by the app. This directory is
  git-ignored; real user data must never be committed. Override its location
  with the `QUIZMASTER_RUNTIME_DIR` environment variable.
- A legacy local `data/database.json` / `data/quizzes.json` is copied into
  the runtime location once, so existing local accounts are preserved.
- JSON writes are atomic (temp file + rename). For multi-user production use,
  migrate to SQLite/a real database — JSON files do not provide transactions
  or safe concurrent writers.

## Tests

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Covers hashed seed passwords, unique quiz options/valid answer keys,
legacy-plaintext upgrade on login, duplicate-option rejection, and that
public registration cannot grant itself admin (`is_admin` is ignored).

## Security Notes

- The Flask secret key comes from the `SECRET_KEY` environment variable
  (set a long random value before any public deployment).
- Debug mode is off by default (`FLASK_DEBUG=1` to enable it).
- Passwords are stored hashed (Werkzeug scrypt), never in plain text;
  a legacy plaintext record is re-hashed on successful login.
- Public registration always creates a normal user; admin is only the
  seeded demo account. Change demo passwords before any real deployment.
- Status: educational/demo project, not production-hardened.
