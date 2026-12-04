from typing import Dict, Any, List
from abc import ABC, abstractmethod
import logging

logger = logging.getLogger(__name__)

NOT_ASSESSED = "NOT_ASSESSED"


class ClinicalRiskObserver(ABC):
    """Observer Pattern: Interface for risk state observers."""

    @abstractmethod
    def update(self, event: Dict[str, Any]) -> None:
        pass


class PatientAlertObserver(ClinicalRiskObserver):
    def __init__(self):
        self.notifications: List[Dict[str, Any]] = []

    def update(self, event: Dict[str, Any]) -> None:
        risk_to = event.get("risk_to", "LOW")
        risk_from = event.get("risk_from", NOT_ASSESSED)
        if risk_to == "LOW":
            return
        msg = f"Patient notification: risk assessed as {risk_to}."
        if risk_to in ("HIGH", "CRITICAL"):
            msg += " Please seek medical attention."
        self.notifications.append({
            "type": "patient",
            "message": msg,
            "risk_from": risk_from,
            "risk_to": risk_to,
            "risk_level": risk_to,
            "triggered": risk_to in ("HIGH", "CRITICAL"),
            "delivery": "in_app",
            "timestamp": event.get("timestamp"),
        })
        logger.info(f"[PatientAlertObserver] {msg}")


class ClinicianAlertObserver(ClinicalRiskObserver):
    def __init__(self):
        self.notifications: List[Dict[str, Any]] = []

    def update(self, event: Dict[str, Any]) -> None:
        risk_to = event.get("risk_to", "LOW")
        risk_from = event.get("risk_from", NOT_ASSESSED)
        if risk_to == "LOW":
            return
        if risk_from == NOT_ASSESSED:
            msg = f"Clinician alert: new assessment recorded with risk level {risk_to}."
        elif _order(risk_to) > _order(risk_from):
            msg = f"Clinician alert: risk escalated from {risk_from} to {risk_to}."
        else:
            msg = f"Clinician alert: risk changed from {risk_from} to {risk_to}."
        self.notifications.append({
            "type": "clinician",
            "message": msg,
            "risk_from": risk_from,
            "risk_to": risk_to,
            "assessment_id": event.get("assessment_id"),
            "delivery": "internal_record",
            "triggered": True,
            "timestamp": event.get("timestamp"),
        })
        logger.info(f"[ClinicianAlertObserver] {msg}")


class EmergencyAlertObserver(ClinicalRiskObserver):
    def __init__(self):
        self.notifications: List[Dict[str, Any]] = []
        self.emergency_triggered = False

    def update(self, event: Dict[str, Any]) -> None:
        risk_to = event.get("risk_to", "LOW")
        if risk_to != "CRITICAL":
            return
        self.emergency_triggered = True
        msg = (
            f"EMERGENCY: Critical risk detected for assessment "
            f"{event.get('assessment_id', 'unknown')}. "
            f"Immediate medical intervention required."
        )
        self.notifications.append({
            "type": "emergency",
            "message": msg,
            "risk_from": event.get("risk_from", NOT_ASSESSED),
            "risk_to": risk_to,
            "risk_level": risk_to,
            "triggered": True,
            "delivery": "internal_record",
            "timestamp": event.get("timestamp"),
        })
        logger.warning(f"[EmergencyAlertObserver] {msg}")


def _order(level: str) -> int:
    return {"NOT_ASSESSED": -1, "LOW": 0, "MODERATE": 1, "HIGH": 2, "CRITICAL": 3}.get(level, 0)


class ClinicalRiskSubject:
    """Subject that maintains clinical risk state and notifies observers."""

    RISK_ORDER = {"NOT_ASSESSED": -1, "LOW": 0, "MODERATE": 1, "HIGH": 2, "CRITICAL": 3}

    def __init__(self):
        self._observers: List[ClinicalRiskObserver] = []
        self._risk_level: str = NOT_ASSESSED
        self._risk_transitions: List[Dict[str, Any]] = []

    def attach(self, observer: ClinicalRiskObserver) -> None:
        self._observers.append(observer)

    def detach(self, observer: ClinicalRiskObserver) -> None:
        self._observers.remove(observer)

    def set_risk_level(self, new_level: str, assessment_id: str = None) -> Dict[str, Any]:
        old_level = self._risk_level
        if new_level == old_level:
            return {"changed": False, "risk_level": old_level}

        from datetime import datetime
        timestamp = datetime.now().isoformat()

        event = {
            "risk_from": old_level,
            "risk_to": new_level,
            "assessment_id": assessment_id,
            "timestamp": timestamp,
            "reason": (
                "Initial risk assessment for this assessment record"
                if old_level == NOT_ASSESSED else
                "Risk level recalculated after new information"
            ),
        }

        self._risk_transitions.append(event)
        self._risk_level = new_level
        self._notify_all(event)

        return {"changed": True, "from": old_level, "to": new_level, "timestamp": timestamp}

    def _notify_all(self, event: Dict[str, Any]) -> None:
        for observer in self._observers:
            try:
                observer.update(event)
            except Exception as e:
                logger.error(f"Observer notification failed: {e}")

    @property
    def risk_level(self) -> str:
        return self._risk_level

    @property
    def transitions(self) -> List[Dict[str, Any]]:
        return list(self._risk_transitions)

    def get_all_notifications(self) -> List[Dict[str, Any]]:
        all_notifications = []
        for observer in self._observers:
            if hasattr(observer, "notifications"):
                all_notifications.extend(observer.notifications)
        return all_notifications

    def reset(self) -> None:
        self._risk_level = NOT_ASSESSED
        self._risk_transitions.clear()
        for observer in self._observers:
            if hasattr(observer, "notifications"):
                observer.notifications.clear()
            if hasattr(observer, "emergency_triggered"):
                observer.emergency_triggered = False
