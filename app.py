from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
from functools import wraps
import json
import os
import shutil
import tempfile
import threading
import time
from datetime import datetime

from models.user import User, verify_password
from models.admin import Admin
from models.question import Question
from models.quiz import Quiz, QuizManager
from models.result import QuizResult

app = Flask(__name__)
# Secret key comes from the environment in production.
# The fallback is for local development only — set SECRET_KEY
# to a long random value before any public deployment.
app.secret_key = os.environ.get('SECRET_KEY', 'dev-only-change-me')

# ============ DATABASE MANAGERS ============
# Seed data (committed, read-only demo content) is separate from runtime
# data (created on first run, git-ignored, never committed):
#   data/seed_users.json    -> $QUIZMASTER_RUNTIME_DIR/users.json
#   data/seed_quizzes.json  -> $QUIZMASTER_RUNTIME_DIR/quizzes.json
# Legacy local files data/database.json / data/quizzes.json, if present,
# are copied to the runtime location once so existing local users survive.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RUNTIME_DIR = os.environ.get(
    'QUIZMASTER_RUNTIME_DIR', os.path.join(BASE_DIR, 'data', 'runtime'))

def _bootstrap_runtime_file(runtime_path, seed_path, legacy_path, empty):
    os.makedirs(os.path.dirname(runtime_path), exist_ok=True)
    if os.path.exists(runtime_path):
        return
    for source in (legacy_path, seed_path):
        if source and os.path.exists(source):
            shutil.copyfile(source, runtime_path)
            return
    with open(runtime_path, 'w') as f:
        json.dump(empty, f, indent=4)

def atomic_write_json(filepath, data):
    """Write JSON via temp file + os.replace so a crash cannot corrupt it."""
    directory = os.path.dirname(filepath) or '.'
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, suffix='.tmp')
    try:
        with os.fdopen(fd, 'w') as f:
            json.dump(data, f, indent=4)
        os.replace(tmp, filepath)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise

class JSONDatabase:
    def __init__(self, filepath=None):
        self.filepath = filepath or os.path.join(RUNTIME_DIR, 'users.json')
        self._lock = threading.Lock()
        _bootstrap_runtime_file(
            self.filepath,
            os.path.join(BASE_DIR, 'data', 'seed_users.json'),
            os.path.join(BASE_DIR, 'data', 'database.json'),
            {"users": []})

    def _load_data(self):
        with open(self.filepath, 'r') as f:
            return json.load(f)

    def _save_data(self, data):
        atomic_write_json(self.filepath, data)

    def get_all_users(self):
        return self._load_data()["users"]

    def get_user(self, username):
        users = self.get_all_users()
        for user_data in users:
            if user_data["username"] == username:
                return user_data
        return None

    def save_user(self, user_obj):
      with self._lock:
        data = self._load_data()
        users = data["users"]
        for i, u in enumerate(users):
            if u["username"] == user_obj.username:
                users[i] = user_obj.to_dict()
                break
        else:
            users.append(user_obj.to_dict())
        self._save_data(data)
        return True

    def delete_user(self, username):
        with self._lock:
            data = self._load_data()
            data["users"] = [u for u in data["users"] if u["username"] != username]
            self._save_data(data)
        return True

# Initialize
db = JSONDatabase()
_bootstrap_runtime_file(
    os.path.join(RUNTIME_DIR, 'quizzes.json'),
    os.path.join(BASE_DIR, 'data', 'seed_quizzes.json'),
    os.path.join(BASE_DIR, 'data', 'quizzes.json'),
    {"quizzes": []})
def _repair_duplicate_options(path):
    """Fix duplicate options inherited from legacy/seed quiz data in place."""
    try:
        with open(path) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return
    changed = False
    for quiz in data.get("quizzes", []):
        for q in quiz.get("questions", []):
            seen, fixed = set(), []
            for opt in q.get("options", []):
                if opt in seen:
                    opt = "Sorts a list" if q.get("question_text", "").startswith("What does len()") else f"{opt} (alternative)"
                    while opt in seen:
                        opt += " "
                    changed = True
                seen.add(opt); fixed.append(opt)
            q["options"] = fixed
    if changed:
        atomic_write_json(path, data)

_repair_duplicate_options(os.path.join(RUNTIME_DIR, 'quizzes.json'))
quiz_manager = QuizManager(os.path.join(RUNTIME_DIR, 'quizzes.json'))

# ============ PRE-LOADED QUIZZES (50 MCQs - 5 Topics) ============
def seed_default_quizzes():
    existing = quiz_manager.get_all_quizzes()
    if existing:
        return

    # Topic 1: Python Programming (10 questions)
    python_questions = [
        {"question_text": "What is the output of print(2 ** 3)?", "options": ["6", "8", "9", "4"], "correct_answer": "8", "explanation": "** is exponentiation operator", "points": 1},
        {"question_text": "Which of these is NOT a Python data type?", "options": ["List", "Dictionary", "Array", "Tuple"], "correct_answer": "Array", "explanation": "Python has list, not array natively", "points": 1},
        {"question_text": "What does len() function do?", "options": ["Returns length", "Sorts a list", "Converts to string", "None of these"], "correct_answer": "Returns length", "explanation": "len() returns number of items", "points": 1},
        {"question_text": "What is the correct file extension for Python?", "options": [".py", ".python", ".pt", ".p"], "correct_answer": ".py", "explanation": ".py is standard extension", "points": 1},
        {"question_text": "Which keyword is used for function in Python?", "options": ["func", "def", "function", "define"], "correct_answer": "def", "explanation": "def keyword defines functions", "points": 1},
        {"question_text": "What is a lambda function?", "options": ["Anonymous function", "Named function", "Loop function", "Module function"], "correct_answer": "Anonymous function", "explanation": "Lambda creates anonymous functions", "points": 2},
        {"question_text": "Which method removes last item from list?", "options": ["remove()", "pop()", "delete()", "last()"], "correct_answer": "pop()", "explanation": "pop() removes and returns last item", "points": 1},
        {"question_text": "What does __init__ represent?", "options": ["Constructor", "Destructor", "Initializer", "Module"], "correct_answer": "Constructor", "explanation": "__init__ is constructor method", "points": 2},
        {"question_text": "Which module is used for regular expressions?", "options": ["regex", "re", "regexp", "expression"], "correct_answer": "re", "explanation": "re module handles regex", "points": 1},
        {"question_text": "What is the output of [1, 2, 3] + [4, 5]?", "options": ["[1,2,3,4,5]", "Error", "[5,7]", "[1,2,3]"], "correct_answer": "[1,2,3,4,5]", "explanation": "Lists concatenate with +", "points": 1},
    ]

    # Topic 2: Web Development (10 questions)
    web_questions = [
        {"question_text": "What does HTML stand for?", "options": ["Hyper Text Markup Language", "High Tech Modern Language", "Hyper Transfer Markup Language", "None"], "correct_answer": "Hyper Text Markup Language", "explanation": "HTML = HyperText Markup Language", "points": 1},
        {"question_text": "Which CSS property changes text color?", "options": ["text-color", "font-color", "color", "foreground"], "correct_answer": "color", "explanation": "color property sets text color", "points": 1},
        {"question_text": "What is the correct HTTP method to retrieve data?", "options": ["POST", "GET", "PUT", "DELETE"], "correct_answer": "GET", "explanation": "GET retrieves data from server", "points": 1},
        {"question_text": "Which JavaScript method converts JSON to object?", "options": ["JSON.parse()", "JSON.stringify()", "JSON.toObject()", "JSON.convert()"], "correct_answer": "JSON.parse()", "explanation": "JSON.parse() parses JSON string", "points": 1},
        {"question_text": "What is the default port for HTTP?", "options": ["80", "443", "8080", "3000"], "correct_answer": "80", "explanation": "HTTP uses port 80 by default", "points": 1},
        {"question_text": "Which tag is used for JavaScript in HTML?", "options": ["<js>", "<script>", "<javascript>", "<code>"], "correct_answer": "<script>", "explanation": "<script> tag embeds JavaScript", "points": 1},
        {"question_text": "What does API stand for?", "options": ["Application Programming Interface", "Advanced Programming Interface", "Application Process Interface", "None"], "correct_answer": "Application Programming Interface", "explanation": "API = Application Programming Interface", "points": 1},
        {"question_text": "Which CSS framework is developed by Twitter?", "options": ["Foundation", "Materialize", "Bootstrap", "Bulma"], "correct_answer": "Bootstrap", "explanation": "Bootstrap was created by Twitter", "points": 1},
        {"question_text": "What is the purpose of <meta> tag?", "options": ["Metadata", "Main content", "Media", "Method"], "correct_answer": "Metadata", "explanation": "<meta> provides metadata", "points": 1},
        {"question_text": "Which HTTP status code means 'Not Found'?", "options": ["200", "404", "500", "403"], "correct_answer": "404", "explanation": "404 = Resource not found", "points": 1},
    ]

    # Topic 3: Artificial Intelligence (10 questions)
    ai_questions = [
        {"question_text": "What is the full form of AI?", "options": ["Artificial Intelligence", "Advanced Intelligence", "Automated Intelligence", "None"], "correct_answer": "Artificial Intelligence", "explanation": "AI = Artificial Intelligence", "points": 1},
        {"question_text": "Which algorithm is used for classification?", "options": ["Linear Regression", "Decision Tree", "K-Means", "PCA"], "correct_answer": "Decision Tree", "explanation": "Decision Tree is classification algorithm", "points": 1},
        {"question_text": "What is Machine Learning?", "options": ["Programming", "Learning from data", "Hardware", "Network"], "correct_answer": "Learning from data", "explanation": "ML learns patterns from data", "points": 1},
        {"question_text": "Which library is used for deep learning?", "options": ["NumPy", "TensorFlow", "Pandas", "Matplotlib"], "correct_answer": "TensorFlow", "explanation": "TensorFlow is deep learning framework", "points": 1},
        {"question_text": "What is a Neural Network inspired by?", "options": ["Computer circuits", "Human brain", "Internet", "Math equations"], "correct_answer": "Human brain", "explanation": "Neural networks mimic brain neurons", "points": 1},
        {"question_text": "What is supervised learning?", "options": ["Learning with labels", "Learning without labels", "Learning with rewards", "None"], "correct_answer": "Learning with labels", "explanation": "Supervised uses labeled data", "points": 2},
        {"question_text": "Which is NOT a type of neural network?", "options": ["CNN", "RNN", "KNN", "GAN"], "correct_answer": "KNN", "explanation": "KNN is algorithm, not neural network", "points": 2},
        {"question_text": "What is the activation function in output layer for binary classification?", "options": ["ReLU", "Sigmoid", "Tanh", "Linear"], "correct_answer": "Sigmoid", "explanation": "Sigmoid outputs 0-1 probability", "points": 2},
        {"question_text": "What is overfitting?", "options": ["Model too simple", "Model too complex", "Model perfect", "None"], "correct_answer": "Model too complex", "explanation": "Overfitting = learns noise in training", "points": 2},
        {"question_text": "Which metric is used for regression problems?", "options": ["Accuracy", "MSE", "Precision", "F1-Score"], "correct_answer": "MSE", "explanation": "MSE = Mean Squared Error for regression", "points": 1},
    ]

    # Topic 4: Database Systems (10 questions)
    db_questions = [
        {"question_text": "What does SQL stand for?", "options": ["Structured Query Language", "Simple Query Language", "Standard Query Language", "None"], "correct_answer": "Structured Query Language", "explanation": "SQL = Structured Query Language", "points": 1},
        {"question_text": "Which SQL command retrieves data?", "options": ["GET", "SELECT", "FETCH", "RETRIEVE"], "correct_answer": "SELECT", "explanation": "SELECT retrieves data from tables", "points": 1},
        {"question_text": "What is a primary key?", "options": ["Foreign key", "Unique identifier", "Index", "Constraint"], "correct_answer": "Unique identifier", "explanation": "Primary key uniquely identifies rows", "points": 1},
        {"question_text": "Which database is NoSQL?", "options": ["MySQL", "PostgreSQL", "MongoDB", "Oracle"], "correct_answer": "MongoDB", "explanation": "MongoDB is document-based NoSQL", "points": 1},
        {"question_text": "What is normalization?", "options": ["Data redundancy", "Data organization", "Data deletion", "None"], "correct_answer": "Data organization", "explanation": "Normalization organizes to reduce redundancy", "points": 2},
        {"question_text": "Which join returns all records from left table?", "options": ["INNER JOIN", "RIGHT JOIN", "LEFT JOIN", "FULL JOIN"], "correct_answer": "LEFT JOIN", "explanation": "LEFT JOIN returns all left records", "points": 2},
        {"question_text": "What is ACID in databases?", "options": ["Atomicity, Consistency, Isolation, Durability", "Acid property", "None", "Query type"], "correct_answer": "Atomicity, Consistency, Isolation, Durability", "explanation": "ACID ensures transaction reliability", "points": 2},
        {"question_text": "Which command removes all records from table?", "options": ["DELETE", "DROP", "TRUNCATE", "REMOVE"], "correct_answer": "TRUNCATE", "explanation": "TRUNCATE removes all rows quickly", "points": 1},
        {"question_text": "What is an index in database?", "options": ["Data storage", "Speed up search", "Data type", "Constraint"], "correct_answer": "Speed up search", "explanation": "Indexes speed up data retrieval", "points": 1},
        {"question_text": "Which SQL function counts rows?", "options": ["SUM()", "COUNT()", "TOTAL()", "NUMBER()"], "correct_answer": "COUNT()", "explanation": "COUNT() returns number of rows", "points": 1},
    ]

    # Topic 5: Operating Systems (10 questions)
    os_questions = [
        {"question_text": "What is the main function of OS?", "options": ["Run games", "Manage resources", "Edit documents", "Browse web"], "correct_answer": "Manage resources", "explanation": "OS manages hardware/software resources", "points": 1},
        {"question_text": "Which is NOT an operating system?", "options": ["Windows", "Linux", "Python", "macOS"], "correct_answer": "Python", "explanation": "Python is programming language", "points": 1},
        {"question_text": "What is a process?", "options": ["Program in execution", "File", "Folder", "Hardware"], "correct_answer": "Program in execution", "explanation": "Process = running program", "points": 1},
        {"question_text": "What is virtual memory?", "options": ["RAM", "Hard disk space used as RAM", "Cache", "Register"], "correct_answer": "Hard disk space used as RAM", "explanation": "Virtual memory extends RAM using disk", "points": 2},
        {"question_text": "Which scheduling algorithm is preemptive?", "options": ["FCFS", "Round Robin", "SJF", "None"], "correct_answer": "Round Robin", "explanation": "Round Robin uses time quantum", "points": 2},
        {"question_text": "What is deadlock?", "options": ["Process crash", "Processes waiting forever", "Fast process", "None"], "correct_answer": "Processes waiting forever", "explanation": "Deadlock = circular wait for resources", "points": 2},
        {"question_text": "What is a semaphore?", "options": ["Variable", "Synchronization tool", "File", "Process"], "correct_answer": "Synchronization tool", "explanation": "Semaphore controls access to resources", "points": 2},
        {"question_text": "Which is Linux file system?", "options": ["NTFS", "ext4", "FAT32", "APFS"], "correct_answer": "ext4", "explanation": "ext4 is standard Linux filesystem", "points": 1},
        {"question_text": "What is paging?", "options": ["Memory allocation", "Non-contiguous memory allocation", "File system", "None"], "correct_answer": "Non-contiguous memory allocation", "explanation": "Paging divides memory into fixed pages", "points": 2},
        {"question_text": "What is kernel?", "options": ["Shell", "Core of OS", "Application", "Driver"], "correct_answer": "Core of OS", "explanation": "Kernel is core OS component", "points": 1},
    ]

    quiz_manager.create_quiz(
        title="Python Programming Mastery",
        topic="Python",
        difficulty="medium",
        questions=python_questions,
        created_by="system",
        time_limit=20,
        description="Test your Python programming knowledge with 10 challenging questions!"
    )

    quiz_manager.create_quiz(
        title="Web Development Essentials",
        topic="Web Development",
        difficulty="easy",
        questions=web_questions,
        created_by="system",
        time_limit=15,
        description="HTML, CSS, JavaScript and more!"
    )

    quiz_manager.create_quiz(
        title="AI & Machine Learning Fundamentals",
        topic="Artificial Intelligence",
        difficulty="hard",
        questions=ai_questions,
        created_by="system",
        time_limit=25,
        description="Deep dive into AI, ML, and Neural Networks"
    )

    quiz_manager.create_quiz(
        title="Database Systems Expert",
        topic="Database",
        difficulty="medium",
        questions=db_questions,
        created_by="system",
        time_limit=20,
        description="SQL, NoSQL, and database design principles"
    )

    quiz_manager.create_quiz(
        title="Operating Systems Deep Dive",
        topic="Operating Systems",
        difficulty="hard",
        questions=os_questions,
        created_by="system",
        time_limit=25,
        description="Processes, memory management, and more!"
    )

seed_default_quizzes()

# ============ DECORATORS ============
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        user_data = db.get_user(session['username'])
        if not user_data or user_data.get('role') != 'admin':
            flash('Admin access required!', 'error')
            return redirect(url_for('user_dashboard'))
        return f(*args, **kwargs)
    return decorated_function

# ============ AUTH ROUTES ============
@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        username = data.get('username')
        password = data.get('password')

        user_data = db.get_user(username)
        ok, needs_upgrade = verify_password(user_data['password'], password) if user_data else (False, False)
        if user_data and ok:
            if needs_upgrade:
                # Migrate a legacy plaintext password to a hash on login.
                user = User.from_dict(user_data)
                user.set_password(password)
                db.save_user(user)
            session['username'] = username
            session['role'] = user_data['role']
            session['user_id'] = user_data['id']

            return jsonify({
                "success": True,
                "role": user_data['role'],
                "redirect": url_for('admin_dashboard' if user_data['role'] == 'admin' else 'user_dashboard')
            })
        return jsonify({"success": False, "message": "Invalid credentials!"}), 401

    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        username = data.get('username')
        email = data.get('email')
        password = data.get('password')
        full_name = data.get('full_name', '')
        # Role is assigned by the server, never by the request: any
        # is_admin/role value in a public registration payload is ignored.
        if not username or not email or not password or len(password) < 8:
            return jsonify({"success": False,
                            "message": "Username, email and a password of "
                                       "at least 8 characters are required!"}), 400

        if db.get_user(username):
            return jsonify({"success": False, "message": "Username already exists!"}), 400

        user = User(username, email, password, full_name)
        user.set_password(password)

        db.save_user(user)
        return jsonify({"success": True, "message": "Registration successful!"})

    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ============ USER ROUTES ============
@app.route('/dashboard')
@login_required
def user_dashboard():
    user_data = db.get_user(session['username'])
    stats = User.from_dict(user_data).get_stats()

    all_quizzes = quiz_manager.get_active_quizzes()
    assigned_ids = user_data.get("assigned_quizzes", [])

    assigned_quizzes = [q for q in all_quizzes if q['id'] in assigned_ids]
    general_quizzes = [q for q in all_quizzes if q['id'] not in assigned_ids]

    topics = quiz_manager.get_topics()
    difficulties = ["easy", "medium", "hard"]

    return render_template('user_dashboard.html', 
                         user=user_data, 
                         stats=stats,
                         assigned_quizzes=assigned_quizzes,
                         general_quizzes=general_quizzes,
                         topics=topics,
                         difficulties=difficulties)

@app.route('/quiz/<quiz_id>')
@login_required
def start_quiz(quiz_id):
    quiz = quiz_manager.get_quiz(quiz_id)
    if not quiz:
        return render_template('404.html'), 404

    session['quiz_start_time'] = time.time()
    session['current_quiz_id'] = quiz_id

    questions = quiz.get_questions_for_attempt()

    questions_for_user = []
    for q in questions:
        q_dict = q.to_dict()
        q_dict.pop('correct_answer', None)
        questions_for_user.append(q_dict)

    return render_template('quiz_page.html',
                         quiz=quiz.to_dict(),
                         questions=questions_for_user,
                         time_limit=quiz.time_limit)

@app.route('/api/quiz/submit', methods=['POST'])
@login_required
def submit_quiz():
    data = request.get_json()
    quiz_id = data.get('quiz_id')
    answers = data.get('answers', {})

    start_time = session.get('quiz_start_time', time.time())
    time_taken = int(time.time() - start_time)

    quiz = quiz_manager.get_quiz(quiz_id)
    if not quiz:
        return jsonify({"success": False, "message": "Quiz not found"}), 404

    questions_data = [q.to_dict() for q in quiz.questions]

    result = QuizResult(
        quiz_id=quiz_id,
        quiz_title=quiz.title,
        user_id=session.get('user_id'),
        username=session['username'],
        answers=answers,
        questions_data=questions_data,
        time_taken=time_taken
    )

    user_data = db.get_user(session['username'])
    user = User.from_dict(user_data)
    user.add_attempt(result.to_dict())
    db.save_user(user)

    session.pop('quiz_start_time', None)
    session.pop('current_quiz_id', None)

    return jsonify({
        "success": True,
        "result": result.to_dict(),
        "redirect": url_for('quiz_result', result_id=result.id)
    })

@app.route('/result/<result_id>')
@login_required
def quiz_result(result_id):
    user_data = db.get_user(session['username'])
    attempts = user_data.get('quiz_attempts', [])

    result_data = None
    for attempt in attempts:
        if attempt.get('id') == result_id:
            result_data = attempt
            break

    if not result_data:
        return render_template('404.html'), 404

    return render_template('results.html', result=result_data)

@app.route('/api/user/results')
@login_required
def get_user_results():
    user_data = db.get_user(session['username'])
    return jsonify({
        "attempts": user_data.get('quiz_attempts', []),
        "stats": User.from_dict(user_data).get_stats()
    })

@app.route('/api/user/assigned-quizzes')
@login_required
def get_assigned_quizzes():
    user_data = db.get_user(session['username'])
    assigned_ids = user_data.get('assigned_quizzes', [])
    all_quizzes = quiz_manager.get_active_quizzes()
    assigned = [q for q in all_quizzes if q['id'] in assigned_ids]
    return jsonify({"assigned_quizzes": assigned})

# ============ ADMIN ROUTES ============
@app.route('/admin')
@admin_required
def admin_dashboard():
    admin_data = db.get_user(session['username'])
    admin = Admin.from_dict(admin_data)
    analytics = admin.get_system_analytics(db, quiz_manager)

    all_quizzes = quiz_manager.get_all_quizzes()
    all_users = [u for u in db.get_all_users() if u.get('role') == 'user']

    return render_template('admin_dashboard.html',
                         analytics=analytics,
                         quizzes=all_quizzes,
                         users=all_users,
                         topics=quiz_manager.get_topics())

@app.route('/api/admin/quizzes', methods=['GET', 'POST'])
@admin_required
def admin_quizzes():
    if request.method == 'POST':
        data = request.get_json()

        admin_data = db.get_user(session['username'])
        admin = Admin.from_dict(admin_data)

        quiz = admin.create_quiz(
            quiz_manager=quiz_manager,
            title=data['title'],
            topic=data['topic'],
            difficulty=data['difficulty'],
            questions=data['questions'],
            time_limit=data.get('time_limit', 30),
            description=data.get('description', '')
        )

        db.save_user(admin)

        return jsonify({
            "success": True,
            "quiz": quiz.to_dict(),
            "message": "Quiz created successfully!"
        })

    return jsonify({"quizzes": quiz_manager.get_all_quizzes()})

@app.route('/api/admin/quizzes/<quiz_id>', methods=['DELETE', 'PUT'])
@admin_required
def admin_quiz_detail(quiz_id):
    if request.method == 'DELETE':
        quiz_manager.delete_quiz(quiz_id)
        return jsonify({"success": True, "message": "Quiz deleted!"})

    data = request.get_json()
    quiz_manager.update_quiz(quiz_id, data)
    return jsonify({"success": True, "message": "Quiz updated!"})

@app.route('/api/admin/assign-quiz', methods=['POST'])
@admin_required
def assign_quiz():
    data = request.get_json()
    quiz_id = data.get('quiz_id')
    username = data.get('username')

    admin_data = db.get_user(session['username'])
    admin = Admin.from_dict(admin_data)

    success = admin.assign_quiz_to_user(db, quiz_id, username)

    if success:
        return jsonify({
            "success": True,
            "message": f"Quiz assigned to {username}!"
        })

    return jsonify({
        "success": False,
        "message": "Failed to assign quiz. User may not exist or already assigned."
    }), 400

@app.route('/api/admin/users')
@admin_required
def admin_users():
    users = db.get_all_users()
    return jsonify({"users": users})

@app.route('/api/admin/analytics')
@admin_required
def admin_analytics():
    admin_data = db.get_user(session['username'])
    admin = Admin.from_dict(admin_data)
    return jsonify(admin.get_system_analytics(db, quiz_manager))

@app.route('/api/admin/delete-user/<username>', methods=['DELETE'])
@admin_required
def admin_delete_user(username):
    db.delete_user(username)
    return jsonify({"success": True})

# ============ LEADERBOARD ============
@app.route('/leaderboard')
@login_required
def leaderboard():
    users = db.get_all_users()
    leaderboard_data = []

    for u in users:
        if u.get('role') == 'user':
            stats = User.from_dict(u).get_stats()
            leaderboard_data.append({
                "username": u['username'],
                "full_name": u.get('full_name', u['username']),
                "avatar": u.get('avatar', 'fa-solid fa-user'),
                "rank": stats['rank'],
                "total_score": stats['total_score'],
                "average_score": stats['average_score'],
                "total_attempts": stats['total_attempts']
            })

    leaderboard_data.sort(key=lambda x: x['total_score'], reverse=True)

    for i, entry in enumerate(leaderboard_data):
        entry['position'] = i + 1

    return render_template('leaderboard.html', leaderboard=leaderboard_data)

# ============ ERROR HANDLERS ============
@app.errorhandler(404)
def not_found(e):
    return render_template('404.html'), 404

if __name__ == '__main__':
    app.run(debug=os.environ.get('FLASK_DEBUG', '0') == '1', port=5000)
