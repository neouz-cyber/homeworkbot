import sqlite3
from typing import List, Dict, Any, Optional
from pathlib import Path
from config import DATABASE_NAME, OWNER_ID

DB_PATH = Path(__file__).resolve().parent / DATABASE_NAME

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes the database and creates all required tables."""
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # 1. Users table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            mode TEXT DEFAULT 'simple', -- 'simple' or 'complex'
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        
        # 2. Simple reminders table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS simple_reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            reminder_text TEXT,
            reminder_time TEXT, -- "HH:MM" format
            is_active INTEGER DEFAULT 1,
            FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
        )
        """)
        
        # 3. Classes table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS classes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            class_name TEXT,
            telegram_chat_id TEXT, -- e.g., "-100123456"
            telegram_topic_id INTEGER, -- Thread ID for Telegram Topic (optional)
            homework_send_time TEXT DEFAULT '08:00', -- "HH:MM"
            teacher_reminder_time TEXT DEFAULT '06:00', -- "HH:MM"
            is_active INTEGER DEFAULT 1,
            FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
        )
        """)
        
        # 4. Homeworks table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS homeworks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_id INTEGER,
            homework_text TEXT,
            scheduled_date TEXT, -- "YYYY-MM-DD"
            scheduled_time TEXT DEFAULT '08:00', -- "HH:MM"
            is_sent INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(class_id) REFERENCES classes(id) ON DELETE CASCADE
        )
        """)
        
        # 5. Teachers table (managed by owner)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS teachers (
            user_id INTEGER PRIMARY KEY,
            full_name TEXT,
            is_active INTEGER DEFAULT 1,
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        
        # Migration: Add scheduled_time to homeworks if it doesn't exist yet
        try:
            cursor.execute("ALTER TABLE homeworks ADD COLUMN scheduled_time TEXT DEFAULT '08:00'")
        except sqlite3.OperationalError:
            pass
            
        # Migration: Add telegram_topic_id to classes if it doesn't exist yet
        try:
            cursor.execute("ALTER TABLE classes ADD COLUMN telegram_topic_id INTEGER")
        except sqlite3.OperationalError:
            pass
            
        conn.commit()

# --- USER FUNCTIONS ---

def register_user_if_not_exists(user_id: int):
    """Registers a user if they don't exist in the database."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO users (user_id, mode) VALUES (?, 'simple')", (user_id,))
        conn.commit()

def get_user_mode(user_id: int) -> str:
    """Returns the current mode of the user."""
    register_user_if_not_exists(user_id)
    with get_connection() as conn:
        cursor = conn.cursor()
        row = cursor.execute("SELECT mode FROM users WHERE user_id = ?", (user_id,)).fetchone()
        return row['mode'] if row else 'simple'

def set_user_mode(user_id: int, mode: str):
    """Sets the mode of the user ('simple' or 'complex')."""
    register_user_if_not_exists(user_id)
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET mode = ? WHERE user_id = ?", (mode, user_id))
        conn.commit()

# --- TEACHER MANAGEMENT FUNCTIONS (OWNER ONLY) ---

def is_authorized(user_id: int) -> bool:
    """Checks if the user is the owner or a registered active teacher."""
    if user_id == OWNER_ID:
        return True
    with get_connection() as conn:
        cursor = conn.cursor()
        row = cursor.execute(
            "SELECT * FROM teachers WHERE user_id = ? AND is_active = 1",
            (user_id,)
        ).fetchone()
        return row is not None

def is_owner(user_id: int) -> bool:
    """Checks if the user is the owner."""
    return user_id == OWNER_ID

def add_teacher(user_id: int, full_name: str):
    """Adds a new teacher (owner only)."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO teachers (user_id, full_name, is_active) VALUES (?, ?, 1)",
            (user_id, full_name)
        )
        conn.commit()

def remove_teacher(user_id: int):
    """Removes a teacher (owner only)."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM teachers WHERE user_id = ?", (user_id,))
        # Also clean up teacher's data
        cursor.execute("DELETE FROM simple_reminders WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM homeworks WHERE class_id IN (SELECT id FROM classes WHERE user_id = ?)", (user_id,))
        cursor.execute("DELETE FROM classes WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
        conn.commit()

def get_all_teachers() -> List[Dict[str, Any]]:
    """Returns a list of all teachers."""
    with get_connection() as conn:
        cursor = conn.cursor()
        rows = cursor.execute("SELECT * FROM teachers ORDER BY added_at DESC").fetchall()
        return [dict(row) for row in rows]

def get_teacher(user_id: int) -> Optional[Dict[str, Any]]:
    """Returns a specific teacher."""
    with get_connection() as conn:
        cursor = conn.cursor()
        row = cursor.execute("SELECT * FROM teachers WHERE user_id = ?", (user_id,)).fetchone()
        return dict(row) if row else None

# --- SIMPLE REMINDER FUNCTIONS ---

def add_reminder(user_id: int, text: str, time_str: str) -> int:
    """Adds a simple reminder for the teacher."""
    register_user_if_not_exists(user_id)
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO simple_reminders (user_id, reminder_text, reminder_time) VALUES (?, ?, ?)",
            (user_id, text, time_str)
        )
        conn.commit()
        return cursor.lastrowid

def get_reminders(user_id: int) -> List[Dict[str, Any]]:
    """Returns all reminders of a user."""
    with get_connection() as conn:
        cursor = conn.cursor()
        rows = cursor.execute("SELECT * FROM simple_reminders WHERE user_id = ?", (user_id,)).fetchall()
        return [dict(row) for row in rows]

def get_reminder(reminder_id: int, user_id: int) -> Optional[Dict[str, Any]]:
    """Returns a specific reminder."""
    with get_connection() as conn:
        cursor = conn.cursor()
        row = cursor.execute("SELECT * FROM simple_reminders WHERE id = ? AND user_id = ?", (reminder_id, user_id)).fetchone()
        return dict(row) if row else None

def update_reminder(reminder_id: int, user_id: int, text: str, time_str: str):
    """Updates a specific reminder's text and time."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE simple_reminders SET reminder_text = ?, reminder_time = ? WHERE id = ? AND user_id = ?",
            (text, time_str, reminder_id, user_id)
        )
        conn.commit()

def delete_reminder(reminder_id: int, user_id: int):
    """Deletes a specific reminder."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM simple_reminders WHERE id = ? AND user_id = ?", (reminder_id, user_id))
        conn.commit()

def get_all_active_reminders_by_time(time_str: str) -> List[Dict[str, Any]]:
    """Used by the scheduler to find active reminders for a specific HH:MM time."""
    with get_connection() as conn:
        cursor = conn.cursor()
        rows = cursor.execute(
            "SELECT * FROM simple_reminders WHERE reminder_time = ? AND is_active = 1",
            (time_str,)
        ).fetchall()
        return [dict(row) for row in rows]

# --- COMPLEX MODE CLASS FUNCTIONS ---

def add_class(user_id: int, name: str, chat_id: str, topic_id: Optional[int] = None, send_time: str = '08:00', reminder_time: str = '06:00') -> int:
    """Adds a new class/group."""
    register_user_if_not_exists(user_id)
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO classes (user_id, class_name, telegram_chat_id, telegram_topic_id, homework_send_time, teacher_reminder_time) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, name, chat_id, topic_id, send_time, reminder_time)
        )
        conn.commit()
        return cursor.lastrowid

def get_classes(user_id: int) -> List[Dict[str, Any]]:
    """Returns all classes created by a teacher."""
    with get_connection() as conn:
        cursor = conn.cursor()
        rows = cursor.execute("SELECT * FROM classes WHERE user_id = ?", (user_id,)).fetchall()
        return [dict(row) for row in rows]

def get_class(class_id: int, user_id: int) -> Optional[Dict[str, Any]]:
    """Returns a specific class."""
    with get_connection() as conn:
        cursor = conn.cursor()
        row = cursor.execute("SELECT * FROM classes WHERE id = ? AND user_id = ?", (class_id, user_id)).fetchone()
        return dict(row) if row else None

def update_class(class_id: int, user_id: int, name: str, chat_id: str, topic_id: Optional[int], send_time: str, reminder_time: str):
    """Updates a class's details."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """UPDATE classes 
               SET class_name = ?, telegram_chat_id = ?, telegram_topic_id = ?, homework_send_time = ?, teacher_reminder_time = ? 
               WHERE id = ? AND user_id = ?""",
            (name, chat_id, topic_id, send_time, reminder_time, class_id, user_id)
        )
        conn.commit()

def delete_class(class_id: int, user_id: int):
    """Deletes a class."""
    with get_connection() as conn:
        cursor = conn.cursor()
        # Deleting a class will cascade delete homeworks if foreign key constraint is enabled,
        # but to be safe and cross-platform robust, we delete manually too.
        cursor.execute("DELETE FROM homeworks WHERE class_id = ?", (class_id,))
        cursor.execute("DELETE FROM classes WHERE id = ? AND user_id = ?", (class_id, user_id))
        conn.commit()

def get_all_classes_by_reminder_time(time_str: str) -> List[Dict[str, Any]]:
    """Returns classes where teacher reminder matches HH:MM."""
    with get_connection() as conn:
        cursor = conn.cursor()
        rows = cursor.execute("SELECT * FROM classes WHERE teacher_reminder_time = ? AND is_active = 1", (time_str,)).fetchall()
        return [dict(row) for row in rows]

def get_all_classes_by_send_time(time_str: str) -> List[Dict[str, Any]]:
    """Returns classes where homework sending matches HH:MM."""
    with get_connection() as conn:
        cursor = conn.cursor()
        rows = cursor.execute("SELECT * FROM classes WHERE homework_send_time = ? AND is_active = 1", (time_str,)).fetchall()
        return [dict(row) for row in rows]

# --- HOMEWORK FUNCTIONS ---

def add_homework(class_id: int, text: str, scheduled_date: str, scheduled_time: str = '08:00') -> int:
    """Schedules a homework for a class."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO homeworks (class_id, homework_text, scheduled_date, scheduled_time, is_sent) VALUES (?, ?, ?, ?, 0)",
            (class_id, text, scheduled_date, scheduled_time)
        )
        conn.commit()
        return cursor.lastrowid

def get_class_homeworks(class_id: int) -> List[Dict[str, Any]]:
    """Returns all homework scheduled for a class, ordered by target date and time."""
    with get_connection() as conn:
        cursor = conn.cursor()
        rows = cursor.execute("SELECT * FROM homeworks WHERE class_id = ? ORDER BY scheduled_date ASC, scheduled_time ASC", (class_id,)).fetchall()
        return [dict(row) for row in rows]

def get_homework(homework_id: int) -> Optional[Dict[str, Any]]:
    """Returns a specific homework."""
    with get_connection() as conn:
        cursor = conn.cursor()
        row = cursor.execute("SELECT * FROM homeworks WHERE id = ?", (homework_id,)).fetchone()
        return dict(row) if row else None

def delete_homework(homework_id: int):
    """Deletes a homework item."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM homeworks WHERE id = ?", (homework_id,))
        conn.commit()

def update_homework(homework_id: int, text: str, scheduled_date: str, scheduled_time: str = '08:00'):
    """Updates a homework item's text, scheduled date and time."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE homeworks SET homework_text = ?, scheduled_date = ?, scheduled_time = ? WHERE id = ?",
            (text, scheduled_date, scheduled_time, homework_id)
        )
        conn.commit()

def get_unsent_homework_for_class_on_date(class_id: int, date_str: str) -> List[Dict[str, Any]]:
    """Finds unsent homework for a specific class and date (YYYY-MM-DD)."""
    with get_connection() as conn:
        cursor = conn.cursor()
        rows = cursor.execute(
            "SELECT * FROM homeworks WHERE class_id = ? AND scheduled_date = ? AND is_sent = 0",
            (class_id, date_str)
        ).fetchall()
        return [dict(row) for row in rows]

def get_unsent_homeworks_by_datetime(date_str: str, time_str: str) -> List[Dict[str, Any]]:
    """Finds all unsent homework across active classes scheduled for a specific date and time."""
    with get_connection() as conn:
        cursor = conn.cursor()
        rows = cursor.execute(
            """SELECT h.*, c.telegram_chat_id, c.telegram_topic_id, c.class_name, c.user_id 
               FROM homeworks h
               JOIN classes c ON h.class_id = c.id
               WHERE h.scheduled_date = ? AND h.scheduled_time = ? AND h.is_sent = 0 AND c.is_active = 1""",
            (date_str, time_str)
        ).fetchall()
        return [dict(row) for row in rows]

def mark_homework_as_sent(homework_id: int):
    """Marks a homework item as successfully sent."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE homeworks SET is_sent = 1 WHERE id = ?", (homework_id,))
        conn.commit()
