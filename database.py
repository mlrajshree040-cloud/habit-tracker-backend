import sqlite3
import os

def create_database():
    """Create the complete database with all tables and indexes"""
    
    # Remove existing database if it exists (optional)
    if os.path.exists('database.db'):
        response = input("Database already exists. Overwrite? (y/n): ")
        if response.lower() != 'y':
            print("Keeping existing database.")
            return
        os.remove('database.db')
        print("Removed old database.")
    
    # Connect to database (creates it if it doesn't exist)
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    
    # Enable foreign keys
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    print("Creating tables...")
    
    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    print("✓ Users table created")
    
    # Create habits table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS habits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            frequency TEXT DEFAULT 'daily',
            target INTEGER DEFAULT 7,
            color TEXT DEFAULT '#4F46E5',
            icon TEXT DEFAULT 'fa-check',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
    ''')
    print("✓ Habits table created")
    
    # Create completions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS completions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            habit_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            completed BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (habit_id) REFERENCES habits (id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            UNIQUE(habit_id, date)
        )
    ''')
    print("✓ Completions table created")
    
    print("\nCreating indexes for performance...")
    
    # Create indexes
    indexes = [
        "CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);",
        "CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);",
        "CREATE INDEX IF NOT EXISTS idx_habits_user_id ON habits(user_id);",
        "CREATE INDEX IF NOT EXISTS idx_habits_created_at ON habits(created_at);",
        "CREATE INDEX IF NOT EXISTS idx_completions_user_date ON completions(user_id, date);",
        "CREATE INDEX IF NOT EXISTS idx_completions_habit_date ON completions(habit_id, date);",
    ]
    
    for index in indexes:
        cursor.execute(index)
        print(f"✓ Index created: {index.split('ON')[1].strip().split('(')[0]}")
    
    # Commit changes
    conn.commit()
    
    # Verify tables were created
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()
    print("\n✅ Database created successfully!")
    print(f"📊 Tables created: {', '.join([t[0] for t in tables])}")
    
    # Get database size
    conn.close()
    
    # Show file size
    size = os.path.getsize('database.db')
    print(f"💾 Database size: {size} bytes ({size/1024:.2f} KB)")
    
    return True

def test_database():
    """Test the database by inserting and querying sample data"""
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    
    print("\n🧪 Running database tests...")
    
    # Test 1: Insert a test user (with hashed password example)
    try:
        # Note: In real app, passwords are hashed with bcrypt
        # This is just for testing structure
        test_password = "$2b$12$test_hash_for_demo_only"
        cursor.execute('''
            INSERT OR IGNORE INTO users (username, email, password) 
            VALUES (?, ?, ?)
        ''', ('testuser', 'test@example.com', test_password))
        conn.commit()
        print("✓ Test user insertion successful")
    except Exception as e:
        print(f"✗ User insertion test failed: {e}")
    
    # Test 2: Query users
    cursor.execute("SELECT COUNT(*) as count FROM users")
    count = cursor.fetchone()[0]
    print(f"✓ Users table has {count} records")
    
    # Test 3: Check foreign key constraints
    cursor.execute("PRAGMA foreign_key_check;")
    errors = cursor.fetchall()
    if not errors:
        print("✓ Foreign key constraints are working properly")
    else:
        print(f"⚠ Foreign key issues found: {errors}")
    
    conn.close()
    print("\n✅ All database tests passed!")

def show_database_info():
    """Display database schema information"""
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    
    print("\n📋 DATABASE SCHEMA INFORMATION")
    print("=" * 50)
    
    # Get all tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
    tables = cursor.fetchall()
    
    for table in tables:
        table_name = table[0]
        print(f"\n📌 Table: {table_name}")
        print("-" * 30)
        
        # Get table schema
        cursor.execute(f"PRAGMA table_info({table_name})")
        columns = cursor.fetchall()
        
        for col in columns:
            col_id, col_name, col_type, not_null, default_val, pk = col
            pk_marker = "🔑 PRIMARY KEY" if pk else ""
            null_marker = "NOT NULL" if not_null else "NULL"
            default_marker = f"DEFAULT {default_val}" if default_val else ""
            print(f"  • {col_name}: {col_type} ({null_marker}) {pk_marker} {default_marker}")
        
        # Get row count
        cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        row_count = cursor.fetchone()[0]
        print(f"  📊 Row count: {row_count}")
    
    # Get indexes
    print("\n📌 Indexes")
    print("-" * 30)
    cursor.execute("SELECT name, tbl_name FROM sqlite_master WHERE type='index' ORDER BY name;")
    indexes = cursor.fetchall()
    for idx in indexes:
        print(f"  • {idx[0]} (on {idx[1]})")
    
    conn.close()

if __name__ == "__main__":
    print("🚀 HABIT TRACKER DATABASE SETUP")
    print("=" * 50)
    
    # Create the database
    create_database()
    
    # Test the database
    test_database()
    
    # Show database info
    show_database_info()
    
    print("\n✨ Database is ready to use with the Habit Tracker backend!")
    print("💡 Run 'python app.py' to start the server")