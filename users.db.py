import sqlite3

# Create or connect to users.db
conn = sqlite3.connect('users.db')
cur = conn.cursor()

# Create the users table (if not already created)
cur.execute('''
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    email TEXT UNIQUE,
    password TEXT
)
''')

conn.commit()
conn.close()

print("✅ Database and table created successfully!")
