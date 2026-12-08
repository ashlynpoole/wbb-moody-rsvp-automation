import sqlite3
from pathlib import Path

# Locate the database inside moody-scraper/data/
db_path = Path(__file__).resolve().parent / "data" / "events_database.db"

if not db_path.exists():
    print(f"❌ Database file not found at: {db_path}")
else:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Target both case variations of Men's and Women's Basketball
    delete_query = """
    DELETE FROM events 
    WHERE LOWER(title) LIKE '%texas mbb%' 
       OR LOWER(title) LIKE '%texas wbb%'
    """
    
    cursor.execute(delete_query)
    conn.commit()

    print(f"🧹 Successfully removed {cursor.rowcount} basketball event(s) from the database.")
    conn.close()