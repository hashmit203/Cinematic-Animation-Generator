import sqlite3


def _connect(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_history_db(db_path):
    conn = _connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id TEXT NOT NULL UNIQUE,
            filename TEXT NOT NULL,
            title TEXT,
            motion TEXT,
            seconds INTEGER,
            intensity REAL,
            resolution TEXT,
            output_path TEXT,
            caption TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()


def add_history_entry(db_path, entry):
    init_history_db(db_path)
    conn = _connect(db_path)
    try:
        conn.execute(
            """
            INSERT OR REPLACE INTO history (
                job_id, filename, title, motion, seconds, intensity, resolution,
                output_path, caption, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """,
            (
                entry.get("job_id"),
                entry.get("filename"),
                entry.get("title") or "",
                entry.get("motion"),
                entry.get("seconds"),
                entry.get("intensity"),
                entry.get("resolution"),
                entry.get("output_path"),
                entry.get("caption") or "",
            ),
        )
        conn.commit()
    finally:
        conn.close()


def get_history(db_path):
    init_history_db(db_path)
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            """
            SELECT job_id, filename, title, motion, seconds, intensity, resolution,
                   output_path, caption, created_at
            FROM history
            ORDER BY created_at DESC
            LIMIT 20
            """
        ).fetchall()
    finally:
        conn.close()
    return [dict(row) for row in rows]


def delete_history_entry(db_path, job_id):
    init_history_db(db_path)
    conn = _connect(db_path)
    try:
        row = conn.execute(
            "SELECT output_path FROM history WHERE job_id = ?",
            (job_id,),
        ).fetchone()
        if row is None:
            return None
        conn.execute("DELETE FROM history WHERE job_id = ?", (job_id,))
        conn.commit()
        return row["output_path"]
    finally:
        conn.close()
