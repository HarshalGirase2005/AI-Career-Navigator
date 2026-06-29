import sqlite3
import json
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "career_navigator.db")
SEED_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "seed_data.json")

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    # Create tables
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        current_role TEXT,
        target_role TEXT,
        resume_text TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS skills (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE,
        category TEXT,
        description TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS user_skills (
        user_id INTEGER,
        skill_id INTEGER,
        proficiency TEXT,
        PRIMARY KEY (user_id, skill_id),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        company TEXT,
        description TEXT,
        required_skills TEXT, -- Comma-separated list of skill names
        location TEXT,
        salary TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS courses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        provider TEXT,
        url TEXT,
        associated_skills TEXT -- Comma-separated list of skill names
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS career_paths (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        from_role TEXT,
        to_role TEXT,
        steps TEXT,
        timeline TEXT,
        UNIQUE(from_role, to_role)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS agent_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        agent_name TEXT,
        action TEXT,
        message TEXT
    )
    """)

    conn.commit()
    conn.close()
    
    # Seed data
    seed_db()

def seed_db():
    if not os.path.exists(SEED_PATH):
        print(f"Seed file not found at {SEED_PATH}")
        return

    with open(SEED_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    conn = get_db_connection()
    cursor = conn.cursor()

    # Check if database is already seeded
    cursor.execute("SELECT COUNT(*) as count FROM skills")
    if cursor.fetchone()["count"] == 0:
        print("Seeding skills...")
        for s in data.get("skills", []):
            cursor.execute(
                "INSERT OR IGNORE INTO skills (name, category, description) VALUES (?, ?, ?)",
                (s["name"], s["category"], s["description"])
            )

    cursor.execute("SELECT COUNT(*) as count FROM jobs")
    if cursor.fetchone()["count"] == 0:
        print("Seeding jobs...")
        for j in data.get("jobs", []):
            cursor.execute(
                "INSERT INTO jobs (title, company, description, required_skills, location, salary) VALUES (?, ?, ?, ?, ?, ?)",
                (j["title"], j["company"], j["description"], j["required_skills"], j["location"], j["salary"])
            )

    cursor.execute("SELECT COUNT(*) as count FROM courses")
    if cursor.fetchone()["count"] == 0:
        print("Seeding courses...")
        for c in data.get("courses", []):
            cursor.execute(
                "INSERT INTO courses (title, provider, url, associated_skills) VALUES (?, ?, ?, ?)",
                (c["title"], c["provider"], c["url"], c["associated_skills"])
            )

    cursor.execute("SELECT COUNT(*) as count FROM career_paths")
    if cursor.fetchone()["count"] == 0:
        print("Seeding career paths...")
        for cp in data.get("career_paths", []):
            cursor.execute(
                "INSERT OR IGNORE INTO career_paths (from_role, to_role, steps, timeline) VALUES (?, ?, ?, ?)",
                (cp["from"], cp["to"], cp["steps"], cp["timeline"])
            )

    conn.commit()
    conn.close()

def save_profile(name, current_role, target_role, resume_text, skills_list):
    """
    Saves a user profile and their associated skills (with default 'Intermediate' proficiency).
    skills_list is a list of skill name strings.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    # Insert user
    cursor.execute(
        "INSERT INTO users (name, current_role, target_role, resume_text) VALUES (?, ?, ?, ?)",
        (name, current_role, target_role, resume_text)
    )
    user_id = cursor.lastrowid

    # Add skills
    for skill_name in skills_list:
        skill_name = skill_name.strip()
        # Find skill id or insert it if new
        cursor.execute("SELECT id FROM skills WHERE name = ?", (skill_name,))
        row = cursor.fetchone()
        if row:
            skill_id = row["id"]
        else:
            cursor.execute(
                "INSERT INTO skills (name, category, description) VALUES (?, 'Extracted', 'Skill extracted from resume')",
                (skill_name,)
            )
            skill_id = cursor.lastrowid

        # Insert user_skill association
        cursor.execute(
            "INSERT OR REPLACE INTO user_skills (user_id, skill_id, proficiency) VALUES (?, ?, ?)",
            (user_id, skill_id, "Intermediate")
        )

    conn.commit()
    conn.close()
    return user_id

def get_profile(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user_row = cursor.fetchone()
    if not user_row:
        conn.close()
        return None

    user = dict(user_row)

    # Get skills
    cursor.execute("""
        SELECT s.name, s.category, us.proficiency 
        FROM user_skills us 
        JOIN skills s ON us.skill_id = s.id 
        WHERE us.user_id = ?
    """, (user_id,))
    
    user["skills"] = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return user

def search_jobs(skills_list):
    """
    Searches jobs and matches based on a list of user skills.
    Calculates a match score percentage based on matching skills.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM jobs")
    all_jobs = [dict(row) for row in cursor.fetchall()]
    conn.close()

    matched_jobs = []
    user_skills_set = {s.lower().strip() for s in skills_list}

    for job in all_jobs:
        req_skills_raw = job.get("required_skills", "")
        req_skills = [s.strip() for s in req_skills_raw.split(",") if s.strip()]
        req_skills_set = {s.lower().strip() for s in req_skills}

        if not req_skills_set:
            match_percentage = 100
            matching_skills = []
            missing_skills = []
        else:
            matching_skills = [s for s in req_skills if s.lower().strip() in user_skills_set]
            missing_skills = [s for s in req_skills if s.lower().strip() not in user_skills_set]
            match_percentage = int((len(matching_skills) / len(req_skills_set)) * 100)

        job_match = job.copy()
        job_match["match_percentage"] = match_percentage
        job_match["matching_skills"] = matching_skills
        job_match["missing_skills"] = missing_skills
        matched_jobs.append(job_match)

    # Sort by match percentage descending
    matched_jobs.sort(key=lambda x: x["match_percentage"], reverse=True)
    return matched_jobs

def get_career_path(from_role, to_role):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM career_paths WHERE LOWER(from_role) = LOWER(?) AND LOWER(to_role) = LOWER(?)",
        (from_role.strip(), to_role.strip())
    )
    row = cursor.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None

def get_recommendations(skills_list):
    """
    Retrieves course recommendations for a list of missing skill names.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    recommendations = []
    for skill in skills_list:
        cursor.execute("SELECT * FROM courses WHERE associated_skills LIKE ?", (f"%{skill}%",))
        rows = cursor.fetchall()
        for row in rows:
            course = dict(row)
            if course not in recommendations:
                recommendations.append(course)
                
    conn.close()
    return recommendations

def log_agent_action(agent_name, action, message):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO agent_logs (agent_name, action, message) VALUES (?, ?, ?)",
        (agent_name, action, message)
    )
    conn.commit()
    conn.close()

def get_agent_logs():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM agent_logs ORDER BY timestamp ASC")
    logs = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return logs

def clear_agent_logs():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM agent_logs")
    conn.commit()
    conn.close()

def clear_database():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users")
    cursor.execute("DELETE FROM user_skills")
    cursor.execute("DELETE FROM agent_logs")
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized and seeded.")
