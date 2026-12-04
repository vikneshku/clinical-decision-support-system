from typing import Dict, Any, List


class RecommendationService:
    """Generates a structured, evidence-aware clinical recommendation.

    Output shape (all sections always present):
      what_was_found  — symptoms + patient details + risk snapshot
      what_matters    — warning signs, missing information, uncertainty
      next_steps      — ordered actions (emergency → urgent → routine)
      why             — evidence summary with source titles/urls
      what_to_monitor — symptoms to watch and when to seek further care

    Legacy keys (next_step, reason, safety_notes, …) are kept for older clients.
    """

    @staticmethod
    def generate(assessment_data: Dict[str, Any]) -> Dict[str, Any]:
        risk = assessment_data.get("risk_assessment", {})
        prediction = assessment_data.get("prediction", {})
        evidence = assessment_data.get("evidence", {})
        context = assessment_data.get("patient_context", {})
        symptoms = assessment_data.get("symptoms", [])
        labels = context.get("symptom_labels") or [
            str(s).replace("_", " ") for s in symptoms
        ]

        risk_level = risk.get("risk_level", "LOW")
        emergency_flags = risk.get("emergency_flags", [])
        missing_from_risk = risk.get("missing_information", [])

        # ------------------------------------------------------------------
        # What was found
        # ------------------------------------------------------------------
        patient_details = {
            "age": context.get("age"),
            "sex": context.get("sex"),
            "duration_days": context.get("duration_days"),
            "severity": context.get("severity"),
            "progression": context.get("progression"),
            "existing_conditions": context.get("existing_conditions", []),
            "medications": context.get("medications", []),
            "allergies": context.get("allergies", []),
        }
        what_was_found = {
            "symptoms": [
                {"id": s, "label": labels[i] if i < len(labels) else str(s).replace("_", " ")}
                for i, s in enumerate(symptoms)
            ],
            "patient_details": {k: v for k, v in patient_details.items() if v not in (None, [], "")},
            "risk_level": risk_level,
            "risk_score": risk.get("risk_score", 0),
            "risk_factors": risk.get("assessment_factors", {}),
        }

        # ------------------------------------------------------------------
        # What matters (warning signs, missing info, uncertainty)
        # ------------------------------------------------------------------
        warning_signs = [
            {
                "type": f.get("symptom") or f.get("type", "unknown"),
                "description": f.get("description", "Warning sign detected"),
            }
            for f in emergency_flags
        ]
        missing = list(missing_from_risk)
        # Conversation-level gaps layered on top of risk assessor gaps
        extra_missing = context.get("missing_information") or []
        for m in extra_missing:
            if m not in missing:
                missing.append(m)

        uncertainty: List[str] = []
        prediction_status = prediction.get(
            "status", "ok" if prediction.get("possible_conditions") else "unknown"
        )
        if prediction_status == "insufficient_data":
            uncertainty.append(
                "Condition ranking was not produced: "
                + (" ".join(prediction.get("reasons", [])) or "not enough information.")
            )
        elif prediction.get("possible_conditions"):
            top = prediction["possible_conditions"][0]
            top_score = top.get("score", top.get("probability", 0))
            if top_score < 30:
                uncertainty.append(
                    f"Top ranked condition '{top.get('condition')}' has a low relative "
                    f"score ({top_score}); the ranking may be unreliable."
                )
            uncertainty.append(
                "Scores are relative rankings from a heuristic model, not calibrated "
                "probabilities or confirmed diagnoses."
            )
        docs = evidence.get("documents", [])
        if evidence.get("status") == "no_relevant_evidence" or not docs:
            uncertainty.append(
                "No sufficiently relevant evidence was retrieved from the local knowledge "
                "base for this presentation."
            )

        what_matters = {
            "warning_signs": warning_signs,
            "missing_information": missing,
            "uncertainty": uncertainty,
            "safety_screened": bool(symptoms) and not emergency_flags,
        }

        # ------------------------------------------------------------------
        # Next steps (NHS-style priority: emergency → urgent → routine)
        # ------------------------------------------------------------------
        next_steps: List[Dict[str, str]] = []

        if emergency_flags or risk_level == "CRITICAL":
            next_steps.append({
                "priority": "emergency",
                "timeframe": "now",
                "action": "Seek emergency medical care immediately.",
                "detail": (
                    "Call your local emergency number (e.g. 911 / 112) or go to the "
                    "nearest emergency department. Do not wait for symptoms to improve. "
                    "If possible, ask someone to stay with you."
                ),
            })
        elif risk_level == "HIGH":
            next_steps.append({
                "priority": "urgent",
                "timeframe": "within 24 hours",
                "action": "Arrange urgent medical assessment.",
                "detail": (
                    "The combination of symptoms and risk factors warrants prompt "
                    "in-person evaluation today or tomorrow — contact your GP, an "
                    "urgent care clinic, or out-of-hours service."
                ),
            })
        elif risk_level == "MODERATE":
            next_steps.append({
                "priority": "soon",
                "timeframe": "within a few days",
                "action": "Schedule a medical appointment.",
                "detail": (
                    "Symptoms should be reviewed by a clinician in the next few days. "
                    "Book a routine appointment and mention everything recorded here."
                ),
            })
        else:
            next_steps.append({
                "priority": "routine",
                "timeframe": "self-care + follow-up",
                "action": "Monitor symptoms and follow up if they change.",
                "detail": (
                    "Current indicators are low risk. Rest, fluids and ordinary "
                    "self-care are reasonable while symptoms are mild. Seek care if "
                    "things worsen or new warning signs appear."
                ),
            })

        if missing:
            next_steps.append({
                "priority": "information",
                "timeframe": "before the next review",
                "action": "Complete the missing details so the assessment can be refined.",
                "detail": "Still needed: " + "; ".join(missing) + ".",
            })

        if prediction_status == "insufficient_data":
            next_steps.append({
                "priority": "information",
                "timeframe": "when convenient",
                "action": "Add more symptom detail to enable a condition ranking.",
                "detail": (
                    "The model will not invent a ranking from thin data. Describing "
                    "duration, severity and associated symptoms usually unlocks it."
                ),
            })

        # ------------------------------------------------------------------
        # Why (evidence with sources)
        # ------------------------------------------------------------------
        sources = [
            {
                "title": d.get("title", "Untitled source"),
                "source": d.get("source", "Local knowledge base"),
                "url": d.get("url"),
                "relevance": d.get("relevance"),
                "relevance_tier": d.get("relevance_tier", "partial"),
                "excerpt": (d.get("excerpt") or "")[:220],
            }
            for d in docs[:5]
        ]
        if evidence.get("status") == "no_relevant_evidence" or not docs:
            evidence_summary = (
                "No sufficiently relevant evidence was found in the local knowledge "
                "base. This guidance is based on the symptom and risk analysis only."
            )
        else:
            strong = sum(1 for d in docs if d.get("relevance_tier") == "strong")
            evidence_summary = (
                f"Grounded in {len(docs)} retrieved source(s) from the local knowledge "
                f"base ({strong} strong match{'es' if strong != 1 else ''}). "
                "Each source lists its retrieval score and matched terms on the Evidence tab."
            )

        why = {
            "evidence_summary": evidence_summary,
            "sources": sources,
            "possible_conditions_summary": (
                "Prediction not available — insufficient data."
                if prediction_status == "insufficient_data"
                else (
                    "Possible conditions (relative ranking, not a diagnosis): "
                    + ", ".join(
                        f"{c['condition']} ({c.get('score', c.get('probability'))}%)"
                        for c in prediction.get("possible_conditions", [])[:3]
                    )
                    if prediction.get("possible_conditions")
                    else "No condition ranking was produced."
                )
            ),
        }

        # ------------------------------------------------------------------
        # What to monitor
        # ------------------------------------------------------------------
        watch_for: List[str] = []
        seek_care_if: List[str] = []
        if "breathing_difficulty" in symptoms or any(
            "breath" in str(f).lower() for f in warning_signs
        ):
            watch_for.append("Breathing — count breaths at rest; note any wheeze or gasping")
            seek_care_if.append("Breathing becomes difficult at rest or you cannot speak in full sentences")
        if "chest_pain" in symptoms or any(
            "chest" in str(f).lower() for f in warning_signs
        ):
            watch_for.append("Chest discomfort — pressure, tightness or pain spreading to arm/jaw")
            seek_care_if.append("Chest pain becomes severe, crushing, or spreads to the arm or jaw")
        if "abdominal_pain" in symptoms:
            watch_for.append("Abdominal pain location and whether it becomes constant or severe")
            seek_care_if.append("Abdominal pain becomes severe, rigid, or is with vomiting blood")
        if "headache" in symptoms:
            watch_for.append("Headache — sudden onset, worst-ever, or with neck stiffness or vision change")
            seek_care_if.append("Headache is sudden and severe, or with confusion, weakness or fainting")
        if "fever" in symptoms or "chills" in symptoms:
            watch_for.append("Temperature — recheck; note how high it goes and for how long")
            seek_care_if.append("Fever stays high despite fluids, or a rash appears with stiff neck")
        if not watch_for:
            watch_for.append("Overall symptom trend — better, same, or worse over the next 24–48 hours")
        if not seek_care_if:
            seek_care_if.extend([
                "Any new emergency warning sign (severe chest pain, breathing difficulty, confusion)",
                "Symptoms worsen significantly instead of stabilising",
            ])
        seek_care_if.append(
            "You feel significantly unwell in a way that is hard to describe — trust that instinct and seek care"
        )

        what_to_monitor = {
            "watch_for": watch_for,
            "seek_care_if": seek_care_if,
            "reassess_timeframe": (
                "Reassess within hours" if risk_level in ("CRITICAL", "HIGH")
                else "Reassess in 24–48 hours" if risk_level == "MODERATE"
                else "Reassess in 48–72 hours or sooner if anything changes"
            ),
        }

        # ------------------------------------------------------------------
        # Legacy-compatible top-level keys
        # ------------------------------------------------------------------
        primary = next_steps[0]
        next_step = primary["action"]
        reason = primary["detail"]

        conditions_text = why["possible_conditions_summary"]
        safety_notes = [
            "This system does not provide a confirmed diagnosis.",
            "Recommendations are decision support based on the information you entered.",
            "Missing clinical information may change the assessment.",
            "Seek urgent medical attention if emergency symptoms occur.",
        ]
        if emergency_flags:
            safety_notes.insert(0, "Emergency warning signs were detected in this assessment.")

        return {
            "what_was_found": what_was_found,
            "what_matters": what_matters,
            "next_steps": next_steps,
            "why": why,
            "what_to_monitor": what_to_monitor,
            # Legacy keys
            "next_step": next_step,
            "reason": reason,
            "risk_level": risk_level,
            "possible_conditions_summary": conditions_text,
            "safety_notes": safety_notes,
            "evidence_note": evidence_summary,
            "medication_info": {
                "checked": bool(context.get("medications")),
                "note": "Medication interaction checking is not configured."
                if context.get("medications")
                else "No medications entered.",
            },
        }
