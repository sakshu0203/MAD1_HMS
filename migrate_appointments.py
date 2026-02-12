import os
import shutil
import sqlite3
from datetime import datetime, timezone
# base folder and DB path
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DB = os.path.join(BASE_DIR, "instance", "hms.db")
#this envolves backup for the db
def create_backup(db_path: str) -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    bak_path = db_path + f".bak.{ts}"
    shutil.copy2(db_path, bak_path)
    return bak_path
#used to check and update columns
def update_colums(db_path: str):
    if not os.path.exists(db_path):
        print(f"DB file does not found at: {db_path}")
        return

    print(f"Back up of DB: {db_path}")
    bak = create_backup(db_path)
    print(f"Backup ready: {bak}")

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.execute("PRAGMA table_info('appointments')")
    old_columns = [r[1] for r in cur.fetchall()]
    print("old appointment columns:", old_columns)

    required_columns = {
        'diagnosis': 'TEXT',
        'treatment': 'TEXT',
        'prescriptions': 'TEXT',
        'updated_at': 'DATETIME',
    }
    #used to check every expected column
    for col, coltype in required_columns.items():
        if col not in old_columns:
            print(f"Adding column {col} {coltype} to appointments table")
            cur.execute(f"ALTER TABLE appointments ADD COLUMN {col} {coltype}")
            # For updated_at, set existing rows to created_at value
            if col == 'updated_at':
                print("existing setting is updated and created")
                cur.execute("UPDATE appointments SET updated_at = created_at WHERE updated_at IS NULL")
        else:
            print(f"Column {col} already exists; skipping")

    conn.commit()
    conn.close()
    print("appointmnet table is updated sucessfully.")

if __name__ == '__main__':
    update_colums(INSTANCE_DB)
