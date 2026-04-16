import os
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity, JWTManager
import bcrypt
from datetime import datetime, timedelta

app = Flask(__name__)
CORS(app)

# JWT Configuration – use environment variable in production!
app.config['JWT_SECRET_KEY'] = os.environ.get('JWT_SECRET_KEY', 'your-super-secret-key-change-this')
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(days=7)
jwt = JWTManager(app)

# Database configuration – read from environment variable (set on Render)
DATABASE_URL = os.environ.get('DATABASE_URL')

def get_db():
    """Get a connection to the PostgreSQL database."""
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL environment variable not set")
    conn = psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)
    return conn

def init_db():
    """Create tables if they don't exist (PostgreSQL version)."""
    conn = get_db()
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Habits table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS habits (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            description TEXT,
            frequency TEXT DEFAULT 'daily',
            target INTEGER DEFAULT 7,
            color TEXT DEFAULT '#4F46E5',
            icon TEXT DEFAULT 'fa-check',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Completions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS completions (
            id SERIAL PRIMARY KEY,
            habit_id INTEGER NOT NULL REFERENCES habits(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            date TEXT NOT NULL,
            completed BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(habit_id, date)
        )
    ''')
    
    conn.commit()
    conn.close()
    print("✅ Database tables checked/created!")

# ---------- HEALTH CHECK ----------
@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({'status': 'healthy', 'message': 'Habit Tracker API is running!'})

# ---------- AUTHENTICATION ----------
@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    
    if not username or not email or not password:
        return jsonify({'error': 'All fields required'}), 400
    
    hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
    
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO users (username, email, password) VALUES (%s, %s, %s)',
            (username, email, hashed)
        )
        conn.commit()
        user_id = cursor.lastrowid
        conn.close()
        
        token = create_access_token(identity=str(user_id))
        return jsonify({
            'message': 'User created successfully',
            'access_token': token,
            'user': {'id': user_id, 'username': username, 'email': email}
        }), 201
    except psycopg2.IntegrityError:
        return jsonify({'error': 'Username or email already exists'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE username = %s', (username,))
    user = cursor.fetchone()
    conn.close()
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    if bcrypt.checkpw(password.encode('utf-8'), user['password'].encode('utf-8')):
        token = create_access_token(identity=str(user['id']))
        return jsonify({
            'message': 'Login successful',
            'access_token': token,
            'user': {'id': user['id'], 'username': user['username'], 'email': user['email']}
        }), 200
    else:
        return jsonify({'error': 'Invalid password'}), 401

# ---------- HABITS ----------
@app.route('/api/habits', methods=['GET'])
@jwt_required()
def get_habits():
    user_id = get_jwt_identity()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        'SELECT * FROM habits WHERE user_id = %s ORDER BY created_at DESC',
        (user_id,)
    )
    habits = cursor.fetchall()
    conn.close()
    return jsonify([dict(h) for h in habits])

@app.route('/api/habits', methods=['POST'])
@jwt_required()
def create_habit():
    user_id = get_jwt_identity()
    data = request.json
    name = data.get('name')
    description = data.get('description', '')
    frequency = data.get('frequency', 'daily')
    target = data.get('target', 7)
    color = data.get('color', '#4F46E5')
    icon = data.get('icon', 'fa-check')
    
    if not name:
        return jsonify({'error': 'Habit name required'}), 400
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO habits (user_id, name, description, frequency, target, color, icon)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING id
    ''', (user_id, name, description, frequency, target, color, icon))
    habit_id = cursor.fetchone()['id']
    conn.commit()
    
    cursor.execute('SELECT * FROM habits WHERE id = %s', (habit_id,))
    habit = cursor.fetchone()
    conn.close()
    return jsonify(dict(habit)), 201

@app.route('/api/habits/<int:habit_id>', methods=['PUT'])
@jwt_required()
def update_habit(habit_id):
    user_id = get_jwt_identity()
    data = request.json
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM habits WHERE id = %s AND user_id = %s', (habit_id, user_id))
    if not cursor.fetchone():
        conn.close()
        return jsonify({'error': 'Habit not found'}), 404
    
    cursor.execute('''
        UPDATE habits SET name=%s, description=%s, frequency=%s, target=%s, color=%s, icon=%s
        WHERE id=%s AND user_id=%s
    ''', (data.get('name'), data.get('description', ''), data.get('frequency', 'daily'),
          data.get('target', 7), data.get('color', '#4F46E5'), data.get('icon', 'fa-check'),
          habit_id, user_id))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Habit updated'})

@app.route('/api/habits/<int:habit_id>', methods=['DELETE'])
@jwt_required()
def delete_habit(habit_id):
    user_id = get_jwt_identity()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM completions WHERE habit_id=%s AND user_id=%s', (habit_id, user_id))
    cursor.execute('DELETE FROM habits WHERE id=%s AND user_id=%s', (habit_id, user_id))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Habit deleted'})

# ---------- COMPLETIONS ----------
@app.route('/api/completions', methods=['GET'])
@jwt_required()
def get_completions():
    user_id = get_jwt_identity()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT habit_id, date FROM completions WHERE user_id=%s', (user_id,))
    rows = cursor.fetchall()
    conn.close()
    
    result = {}
    for row in rows:
        hid = str(row['habit_id'])
        if hid not in result:
            result[hid] = {}
        result[hid][row['date']] = True
    return jsonify(result)

@app.route('/api/completions/toggle', methods=['POST'])
@jwt_required()
def toggle_completion():
    user_id = get_jwt_identity()
    data = request.json
    habit_id = data.get('habit_id')
    date = data.get('date')
    
    if not habit_id or not date:
        return jsonify({'error': 'habit_id and date required'}), 400
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        'SELECT * FROM completions WHERE habit_id=%s AND user_id=%s AND date=%s',
        (habit_id, user_id, date)
    )
    existing = cursor.fetchone()
    
    if existing:
        cursor.execute(
            'DELETE FROM completions WHERE habit_id=%s AND user_id=%s AND date=%s',
            (habit_id, user_id, date)
        )
        completed = False
    else:
        cursor.execute(
            'INSERT INTO completions (habit_id, user_id, date) VALUES (%s, %s, %s)',
            (habit_id, user_id, date)
        )
        completed = True
    
    conn.commit()
    conn.close()
    return jsonify({'completed': completed, 'habit_id': habit_id, 'date': date})

@app.route('/api/completions/stats', methods=['GET'])
@jwt_required()
def get_stats():
    user_id = get_jwt_identity()
    conn = get_db()
    cursor = conn.cursor()
    
    # Total habits
    cursor.execute('SELECT COUNT(*) as total FROM habits WHERE user_id=%s', (user_id,))
    total_habits = cursor.fetchone()['total']
    
    # Completed today
    today = datetime.now().strftime('%Y-%m-%d')
    cursor.execute('SELECT COUNT(*) as completed FROM completions WHERE user_id=%s AND date=%s',
                   (user_id, today))
    completed_today = cursor.fetchone()['completed']
    
    # Current streak (simplified)
    streak = 0
    current_date = datetime.now()
    for i in range(30):
        check_date = (current_date - timedelta(days=i)).strftime('%Y-%m-%d')
        cursor.execute('SELECT COUNT(*) as cnt FROM completions WHERE user_id=%s AND date=%s',
                       (user_id, check_date))
        if cursor.fetchone()['cnt'] > 0:
            streak += 1
        else:
            break
    
    conn.close()
    success_rate = round((completed_today / total_habits * 100) if total_habits > 0 else 0)
    return jsonify({
        'total_habits': total_habits,
        'completed_today': completed_today,
        'current_streak': streak,
        'success_rate': success_rate
    })

# ---------- RUN THE APP ----------
if __name__ == '__main__':
    init_db()
    print("\n🚀 Habit Tracker Backend Starting...")
    print("📍 Server: http://localhost:5000")
    print("📡 API: http://localhost:5000/api/health")
    print("✅ Ready!\n")
    app.run(debug=True, host='0.0.0.0', port=5000)