import sqlite3
import os

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "clinical_dss.db")


def _db_path():
    # Overridable so the test suite can run against a throwaway database.
    return os.environ.get("CLINICAL_DSS_DB") or DEFAULT_DB_PATH


DB_PATH = DEFAULT_DB_PATH


def get_db():
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(app=None):
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            age INTEGER,
            sex TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS assessments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER,
            assessment_id TEXT UNIQUE NOT NULL,
            symptoms_json TEXT NOT NULL,
            patient_context_json TEXT,
            risk_level TEXT DEFAULT 'LOW',
            risk_score REAL DEFAULT 0.0,
            emergency_flags_json TEXT DEFAULT '[]',
            selected_strategy TEXT,
            selection_reason TEXT,
            prediction_json TEXT,
            evidence_json TEXT DEFAULT '[]',
            recommendation_json TEXT,
            safety_validation_json TEXT,
            alerts_json TEXT DEFAULT '[]',
            risk_transitions_json TEXT DEFAULT '[]',
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (patient_id) REFERENCES patients(id)
        );

        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            assessment_id TEXT NOT NULL,
            alert_type TEXT NOT NULL,
            risk_from TEXT,
            risk_to TEXT,
            message TEXT,
            notified_patient INTEGER DEFAULT 0,
            notified_clinician INTEGER DEFAULT 0,
            notified_emergency INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS conversations (
            session_id TEXT PRIMARY KEY,
            state_json TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.commit()
    conn.close()
