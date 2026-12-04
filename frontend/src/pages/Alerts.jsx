import { useState, useEffect } from 'react';
import { useAssessment } from '../contexts/AssessmentContext';
import { getAlerts } from '../services/api';

const RISK_ORDER = ['LOW', 'MODERATE', 'HIGH', 'CRITICAL'];

const OBSERVERS = [
  { type: 'patient', name: 'Patient observer', hint: 'Notifies the patient on any escalation' },
  { type: 'clinician', name: 'Clinician observer', hint: 'Notifies the care team on escalation' },
  { type: 'emergency', name: 'Emergency observer', hint: 'Fires only for CRITICAL risk' },
];

export default function Alerts() {
  const { effectiveAssessment: a, setActiveTab } = useAssessment();
  const [alerts, setAlerts] = useState([]);

  useEffect(() => {
    getAlerts(50).then((d) => setAlerts(d.alerts || [])).catch(() => setAlerts([]));
  }, [a]);

  const transitions = a?.risk_transitions || [];
  const assessmentAlerts = a?.alerts || [];
  const riskLevel = a?.risk_level || null;
  const currentIdx = RISK_ORDER.indexOf(riskLevel);
  const latest = transitions[transitions.length - 1] || null;

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h2>Alerts</h2>
          <p className="page-subtitle">Observer pattern — risk state changes raise notifications</p>
        </div>
        <div className="page-actions">
          <span className="badge badge-muted">Recorded internally — not delivered</span>
        </div>
      </div>

      <div className="note-box">
        <strong>How escalation works:</strong> alerts are raised for MODERATE risk and above.
        An emergency alert fires only at CRITICAL. Every alert is written to this internal
        record — this prototype does not send SMS, email, or contact emergency services.
      </div>

      <section className="card">
        <header className="card-header">
          <h3 className="card-title">Current risk state</h3>
          {riskLevel
            ? <span className={`badge risk-badge risk-${riskLevel.toLowerCase()}`}>{riskLevel}</span>
            : <span className="badge badge-muted">No assessment</span>}
        </header>
        <div className="card-body">
          <div className="risk-state-visual">
            {RISK_ORDER.map((level, i) => {
              const isActive = level === riskLevel;
              const isPast = currentIdx >= 0 && i <= currentIdx;
              return (
                <div key={level} className="risk-step-wrap">
                  <div className={`risk-node ${isActive ? 'active' : ''} ${isPast ? 'past' : ''}`}>
                    <span className="risk-node-dot" />
                    <span className="risk-node-label">{level}</span>
                  </div>
                  {i < RISK_ORDER.length - 1 && <span className={`risk-connector ${isPast ? 'filled' : ''}`} />}
                </div>
              );
            })}
          </div>
          {latest && (
            <div className="transition-card">
              <span className={`risk-badge risk-${String(latest.risk_from).toLowerCase()}`}>{latest.risk_from}</span>
              <span className="transition-arrow">→</span>
              <span className={`risk-badge risk-${String(latest.risk_to).toLowerCase()}`}>{latest.risk_to}</span>
              <span className="mono small muted">
                {latest.timestamp ? new Date(latest.timestamp).toLocaleString() : ''}
              </span>
              <span className="small muted">{latest.reason}</span>
            </div>
          )}
          {!a && (
            <div className="empty-state inline">
              <p className="empty-text">Run an assessment to see risk transitions.</p>
              <button className="btn btn-primary btn-sm" onClick={() => setActiveTab('assessment')}>Go to assessment</button>
            </div>
          )}
        </div>
      </section>

      <div className="grid grid-3">
        {OBSERVERS.map((obs) => {
          const triggered = assessmentAlerts.some((n) => n.type === obs.type);
          return (
            <div key={obs.type} className={`card observer-card ${triggered ? 'triggered' : ''}`}>
              <div className="observer-head">
                <span className="observer-name">{obs.name}</span>
                <span className={`badge ${triggered ? 'badge-yellow' : 'badge-muted'}`}>
                  {triggered ? 'Triggered' : 'Not triggered'}
                </span>
              </div>
              <p className="small muted">{obs.hint}</p>
            </div>
          );
        })}
      </div>

      <section className="card">
        <header className="card-header"><h3 className="card-title">Notifications for this assessment</h3></header>
        <div className="card-body">
          {assessmentAlerts.length ? (
            <ul className="alert-list">
              {assessmentAlerts.map((n, i) => (
                <li key={`${n.type}-${i}`} className={`alert-item alert-${n.type}`}>
                  <span className="alert-type">{n.type}</span>
                  <span className="alert-message">{n.message}</span>
                  <span className="alert-meta mono small">
                    {n.risk_from} → {n.risk_to}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted small">
              {a
                ? 'No notifications were raised — alerts are only generated for MODERATE risk and above.'
                : 'No assessment loaded.'}
            </p>
          )}
          {a?.external_delivery && (
            <div className="note-box">{a.external_delivery.note}</div>
          )}
        </div>
      </section>

      <section className="card">
        <header className="card-header"><h3 className="card-title">Alert log</h3></header>
        <div className="card-body">
          {alerts.length ? (
            <ul className="alert-list">
              {alerts.map((alert, i) => (
                <li key={alert.id || i} className="alert-item">
                  <span className="alert-type">{alert.alert_type}</span>
                  <span className="alert-message">{alert.message}</span>
                  <span className="alert-meta mono small">{alert.created_at}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted small">No alerts recorded yet.</p>
          )}
        </div>
      </section>
    </div>
  );
}
