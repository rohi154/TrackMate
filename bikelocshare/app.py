from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from flask_socketio import SocketIO, emit, join_room
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3

app = Flask(__name__)
app.secret_key = 'your_secret_key'  # Replace with a secure secret key
socketio = SocketIO(app)

# Database initialization
def init_db():
    with sqlite3.connect("database.db") as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                passcode TEXT NOT NULL,
                creator_id INTEGER NOT NULL,
                FOREIGN KEY (creator_id) REFERENCES users (id)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_groups (
                user_id INTEGER,
                group_id INTEGER,
                PRIMARY KEY (user_id, group_id),
                FOREIGN KEY (user_id) REFERENCES users (id),
                FOREIGN KEY (group_id) REFERENCES groups (id)
            )
        ''')

init_db()

@app.route('/', methods=['GET', 'POST'])
def baselogin():
    return redirect(url_for('login'))


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        hashed_password = generate_password_hash(password)

        with sqlite3.connect("database.db") as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, hashed_password))
                conn.commit()
                return redirect(url_for('login'))
            except sqlite3.IntegrityError:
                return "Username already exists!"

    return render_template('signup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        with sqlite3.connect("database.db") as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, password FROM users WHERE username = ?", (username,))
            user = cursor.fetchone()

            if user and check_password_hash(user[1], password):
                session['user_id'] = user[0]
                return redirect(url_for('dashboard'))
            else:
                return "Invalid credentials!"

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('login'))

@app.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']

    if request.method == 'POST':
        # Check if creating or joining a group
        if 'group_name' in request.form:
            # Create a new group
            group_name = request.form['group_name']
            passcode = request.form['passcode']

            with sqlite3.connect("database.db") as conn:
                cursor = conn.cursor()
                cursor.execute("INSERT INTO groups (name, passcode, creator_id) VALUES (?, ?, ?)",
                               (group_name, passcode, user_id))
                group_id = cursor.lastrowid
                cursor.execute("INSERT INTO user_groups (user_id, group_id) VALUES (?, ?)", (user_id, group_id))
                conn.commit()
        elif 'join_passcode' in request.form:
            # Join an existing group
            join_passcode = request.form['join_passcode']

            with sqlite3.connect("database.db") as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT id FROM groups WHERE passcode = ?", (join_passcode,))
                group = cursor.fetchone()
                if group:
                    group_id = group[0]
                    cursor.execute("INSERT OR IGNORE INTO user_groups (user_id, group_id) VALUES (?, ?)", (user_id, group_id))
                    conn.commit()
                else:
                    return "Invalid passcode!"

    # Fetch all groups associated with the user
    with sqlite3.connect("database.db") as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT DISTINCT groups.id, groups.name FROM groups
            LEFT JOIN user_groups ON groups.id = user_groups.group_id
            WHERE user_groups.user_id = ? OR groups.creator_id = ?
        ''', (user_id, user_id))
        groups = cursor.fetchall()

    return render_template('dashboard.html', groups=groups)




@app.route('/map/<int:group_id>')
def map_view(group_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    return render_template('map.html', group_id=group_id)

@socketio.on('location_update')
def handle_location_update(data):
    group_id = data['group_id']
    user_id = data['user_id']
    latitude = data['latitude']
    longitude = data['longitude']

    # Fetch the username from the database
    with sqlite3.connect("database.db") as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT username FROM users WHERE id = ?", (user_id,))
        user = cursor.fetchone()
        username = user[0] if user else 'Unknown'

    # Emit location and username to all users in the group
    emit('update_map', {
        'user_id': user_id,
        'latitude': latitude,
        'longitude': longitude,
        'username': username,
        'group_id': group_id
    }, broadcast=True, to=f"group_{group_id}")



@socketio.on('join_group')
def handle_join_group(data):
    group_id = data['group_id']
    join_room(f"group_{group_id}")

# @socketio.on('location_update')
# def handle_location_update(data):
#     group_id = data['group_id']
#     user_id = data['user_id']
#     latitude = data['latitude']
#     longitude = data['longitude']
#     username = data['username']  # Add username to the data

#     # Emit location to all users in the group (including the username)
#     emit('update_map', {
#         'user_id': user_id,
#         'latitude': latitude,
#         'longitude': longitude,
#         'username': username,
#         'group_id': group_id
#     }, broadcast=True, to=f"group_{group_id}")


if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)

