from typing import Dict, Any, List, Optional
import json
import sqlite3
from ..database import get_db


class AssessmentRepository:
    """Repository Pattern: Abstracts data access for assessments."""

    def save(self, assessment: Dict[str, Any]) -> Dict[str, Any]:
        conn = get_db()
        try:
            conn.execute(
                """INSERT INTO assessments
                   (patient_id, assessment_id, symptoms_json, patient_context_json,
                    risk_level, risk_score, emergency_flags_json, selected_strategy,
                    selection_reason, prediction_json, evidence_json, recommendation_json,
                    safety_validation_json, alerts_json, risk_transitions_json, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    assessment.get("patient_id"),
                    assessment["assessment_id"],
                    json.dumps(assessment.get("symptoms", [])),
                    json.dumps(assessment.get("patient_context", {})),
                    assessment.get("risk_level", "LOW"),
                    assessment.get("risk_score", 0.0),
                    json.dumps(assessment.get("emergency_flags", [])),
                    assessment.get("selected_strategy"),
                    assessment.get("selection_reason"),
                    json.dumps(assessment.get("prediction", {})),
                    json.dumps(assessment.get("evidence", {})),
                    json.dumps(assessment.get("recommendation", {})),
                    json.dumps(assessment.get("safety_validation", {})),
                    json.dumps(assessment.get("alerts", [])),
                    json.dumps(assessment.get("risk_transitions", [])),
                    assessment.get("status", "completed"),
                ),
            )
            conn.commit()
            return {"status": "saved", "assessment_id": assessment["assessment_id"]}
        finally:
            conn.close()

    def find_by_id(self, assessment_id: str) -> Optional[Dict[str, Any]]:
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT * FROM assessments WHERE assessment_id = ?", (assessment_id,)
            ).fetchone()
            if not row:
                return None
            return self._row_to_dict(row)
        finally:
            conn.close()

    def find_all(self, limit: int = 50) -> List[Dict[str, Any]]:
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT * FROM assessments ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [self._row_to_dict(r) for r in rows]
        finally:
            conn.close()

    def update(self, assessment_id: str, updates: Dict[str, Any]) -> bool:
        conn = get_db()
        try:
            set_clauses = []
            values = []
            for key, val in updates.items():
                if key.endswith("_json") or key in (
                    "symptoms_json", "patient_context_json", "prediction_json",
                    "evidence_json", "recommendation_json", "safety_validation_json",
                    "alerts_json", "risk_transitions_json", "emergency_flags_json",
                ):
                    set_clauses.append(f"{key} = ?")
                    values.append(json.dumps(val))
                else:
                    set_clauses.append(f"{key} = ?")
                    values.append(val)
            set_clauses.append("updated_at = CURRENT_TIMESTAMP")
            values.append(assessment_id)
            conn.execute(
                f"UPDATE assessments SET {', '.join(set_clauses)} WHERE assessment_id = ?",
                values,
            )
            conn.commit()
            return True
        finally:
            conn.close()

    def _row_to_dict(self, row) -> Dict[str, Any]:
        d = dict(row)
        list_keys = {"symptoms_json", "alerts_json", "risk_transitions_json", "emergency_flags_json"}
        json_keys = (
            "symptoms_json", "patient_context_json", "prediction_json",
            "evidence_json", "recommendation_json", "safety_validation_json",
            "alerts_json", "risk_transitions_json", "emergency_flags_json",
        )
        for key in json_keys:
            if key not in d:
                continue
            raw = d[key]
            value = None
            if raw:
                try:
                    value = json.loads(raw)
                except (json.JSONDecodeError, TypeError):
                    value = raw
            if value is None:
                value = [] if key in list_keys else {}
            d[key] = value
            # Unprefixed alias so API consumers can read either key.
            d[key[:-len("_json")]] = value
        return d


class PatientRepository:
    """Repository Pattern: Abstracts data access for patients."""

    def save(self, name: str, age: int = None, sex: str = None) -> Dict[str, Any]:
        conn = get_db()
        try:
            cursor = conn.execute(
                "INSERT INTO patients (name, age, sex) VALUES (?, ?, ?)",
                (name, age, sex),
            )
            conn.commit()
            return {"id": cursor.lastrowid, "name": name}
        finally:
            conn.close()

    def find_by_id(self, patient_id: int) -> Optional[Dict[str, Any]]:
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT * FROM patients WHERE id = ?", (patient_id,)
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


class AlertRepository:
    """Repository Pattern: Abstracts data access for alerts."""

    def save(self, alert: Dict[str, Any]) -> Dict[str, Any]:
        conn = get_db()
        try:
            conn.execute(
                """INSERT INTO alerts
                   (assessment_id, alert_type, risk_from, risk_to, message,
                    notified_patient, notified_clinician, notified_emergency)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    alert["assessment_id"],
                    alert["alert_type"],
                    alert.get("risk_from"),
                    alert.get("risk_to"),
                    alert.get("message"),
                    alert.get("notified_patient", 0),
                    alert.get("notified_clinician", 0),
                    alert.get("notified_emergency", 0),
                ),
            )
            conn.commit()
            return {"status": "saved"}
        finally:
            conn.close()

    def find_by_assessment(self, assessment_id: str) -> List[Dict[str, Any]]:
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT * FROM alerts WHERE assessment_id = ? ORDER BY created_at DESC",
                (assessment_id,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def find_all(self, limit: int = 50) -> List[Dict[str, Any]]:
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT * FROM alerts ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()
