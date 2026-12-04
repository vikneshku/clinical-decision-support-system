import { useAssessment } from '../contexts/AssessmentContext';

const CHECK_LABELS = {
  symptom_sufficiency: 'Symptom sufficiency',
  emergency_screening: 'Emergency screening',
  prediction_confidence: 'Prediction confidence',
  medication_check: 'Medication check',
  evidence_availability: 'Evidence availability',
  diagnosis_wording: 'Diagnosis wording',
};

const PRIORITY_BADGE = {
  emergency: 'badge-red',
  urgent: 'badge-red',
  soon: 'badge-yellow',
  routine: 'badge-green',
  information: 'badge-muted',
};

function NoAssessment() {
  const { setActiveTab } = useAssessment();
  return (
    <div className="page">
      <div className="page-header">
        <div><h2>Recommendations</h2><p className="page-subtitle">The pipeline's suggested next step.</p></div>
      </div>
      <div className="card empty-state">
        <div className="empty-icon">→</div>
        <h3 className="empty-title">No recommendation yet</h3>
        <p className="empty-text">Recommendations are produced after prediction, evidence retrieval and safety validation.</p>
        <button className="btn btn-primary" onClick={() => setActiveTab('assessment')}>Go to assessment</button>
      </div>
    </div>
  );
}

function FoundSection({ rec, a }) {
  const found = rec.what_was_found || {};
  const details = found.patient_details || {};
  return (
    <section className="card rec-section">
      <header className="card-header"><h3 className="card-title">1 · What was found</h3></header>
      <div className="card-body">
        <p className="small muted">Based on everything you shared in the conversation.</p>
        <div className="chip-row" style={{ marginTop: '0.5rem' }}>
          {(found.symptoms || []).map((s) => (
            <span key={s.id} className="chip chip-yellow">{s.label}</span>
          ))}
          {!(found.symptoms || []).length && <span className="muted">No symptoms recorded.</span>}
        </div>
        <div className="found-details">
          {details.age != null && (
            <div className="kv-row"><span className="kv-key">Age</span><span className="kv-value">{details.age}</span></div>
          )}
          {details.sex && (
            <div className="kv-row"><span className="kv-key">Sex</span><span className="kv-value">{details.sex}</span></div>
          )}
          {details.duration_days != null && (
            <div className="kv-row"><span className="kv-key">Duration</span><span className="kv-value">{details.duration_days} day{details.duration_days === 1 ? '' : 's'}</span></div>
          )}
          {details.severity && (
            <div className="kv-row"><span className="kv-key">Severity</span><span className="kv-value">{details.severity}</span></div>
          )}
          {details.progression && (
            <div className="kv-row"><span className="kv-key">Progression</span><span className="kv-value">{details.progression}</span></div>
          )}
          {(details.existing_conditions || []).length > 0 && (
            <div className="kv-row"><span className="kv-key">Conditions</span>
              <span className="kv-value">{details.existing_conditions.join(', ')}</span></div>
          )}
          {(details.medications || []).length > 0 && (
            <div className="kv-row"><span className="kv-key">Medications</span>
              <span className="kv-value">{details.medications.join(', ')}</span></div>
          )}
          {(details.allergies || []).length > 0 && (
            <div className="kv-row"><span className="kv-key">Allergies</span>
              <span className="kv-value">{details.allergies.join(', ')}</span></div>
          )}
        </div>
        <div className="chip-row" style={{ marginTop: '0.5rem' }}>
          <span className={`badge risk-badge risk-${(found.risk_level || a.risk_level || 'low').toLowerCase()}`}>
            Risk {found.risk_level || a.risk_level}
          </span>
          <span className="chip chip-muted">Score {Math.round(found.risk_score ?? a.risk_score ?? 0)} (heuristic)</span>
        </div>
      </div>
    </section>
  );
}

function MattersSection({ rec, setActiveTab }) {
  const matters = rec.what_matters || {};
  const signs = matters.warning_signs || [];
  const missing = matters.missing_information || [];
  const uncertainty = matters.uncertainty || [];
  return (
    <section className="card rec-section">
      <header className="card-header"><h3 className="card-title">2 · What matters most</h3></header>
      <div className="card-body">
        {signs.length > 0 && (
          <div className="rec-block rec-block-alert">
            <h4 className="rec-block-title">⚠ Warning signs detected</h4>
            <ul className="reason-list">
              {signs.map((s, i) => (
                <li key={`${s.type}-${i}`}><strong>{s.type}</strong> — {s.description}</li>
              ))}
            </ul>
          </div>
        )}
        {missing.length > 0 && (
          <div className="rec-block">
            <h4 className="rec-block-title">Missing information</h4>
            <ul className="missing-list">
              {missing.map((m) => <li key={m}>{m}</li>)}
            </ul>
            <button className="btn btn-ghost btn-sm" onClick={() => setActiveTab('assessment')}>
              Add missing details
            </button>
          </div>
        )}
        {uncertainty.length > 0 && (
          <div className="rec-block">
            <h4 className="rec-block-title">Uncertainty &amp; limitations</h4>
            <ul className="reason-list">
              {uncertainty.map((u) => <li key={u}>{u}</li>)}
            </ul>
          </div>
        )}
        {signs.length === 0 && missing.length === 0 && uncertainty.length === 0 && (
          <p className="muted">No warning signs, missing information or uncertainty flags were raised.</p>
        )}
      </div>
    </section>
  );
}

function NextStepsSection({ rec }) {
  const steps = rec.next_steps || [];
  return (
    <section className="card rec-section">
      <header className="card-header"><h3 className="card-title">3 · What to do next</h3></header>
      <div className="card-body">
        {!steps.length && <p className="muted">No next steps were produced.</p>}
        <ol className="next-steps">
          {steps.map((step, i) => (
            <li key={`${step.priority}-${i}`} className={`next-step-item priority-${step.priority}`}>
              <div className="next-step-head">
                <span className={`badge ${PRIORITY_BADGE[step.priority] || 'badge-muted'}`}>
                  {step.priority}
                </span>
                <span className="next-step-time">{step.timeframe}</span>
              </div>
              <p className="next-step-action">{step.action}</p>
              {step.detail && <p className="small muted">{step.detail}</p>}
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

function WhySection({ rec, evidence, setActiveTab }) {
  const why = rec.why || {};
  const sources = why.sources || [];
  return (
    <section className="card rec-section">
      <header className="card-header"><h3 className="card-title">4 · Why this recommendation</h3></header>
      <div className="card-body">
        <p className="small">{why.evidence_summary || rec.evidence_note}</p>
        <p className="small" style={{ marginTop: '0.5rem' }}>{why.possible_conditions_summary || rec.possible_conditions_summary}</p>
        {sources.length > 0 && (
          <div className="rec-block" style={{ marginTop: '0.75rem' }}>
            <h4 className="rec-block-title">Evidence sources</h4>
            <ul className="source-list">
              {sources.map((s, i) => (
                <li key={`${s.title}-${i}`} className={`source-item tier-${s.relevance_tier || 'partial'}`}>
                  <div className="source-head">
                    <span className={`badge ${s.relevance_tier === 'strong' ? 'tier-strong' : 'tier-partial'}`}>
                      {s.relevance_tier === 'strong' ? 'Strong' : 'Partial'}
                    </span>
                    <span className="source-title">
                      {s.url ? <a href={s.url} target="_blank" rel="noreferrer">{s.title}</a> : s.title}
                    </span>
                  </div>
                  <span className="source-meta small muted">
                    {s.source}{s.relevance != null ? ` · relevance ${s.relevance}` : ''}
                  </span>
                  {s.excerpt && <p className="source-excerpt small">{s.excerpt}…</p>}
                </li>
              ))}
            </ul>
          </div>
        )}
        <div className="kv-row" style={{ marginTop: '0.5rem' }}>
          <span className="kv-key">Evidence documents</span>
          <span className="kv-value">{evidence.total_retrieved ?? (evidence.documents || []).length}</span>
        </div>
        <button className="btn btn-ghost btn-sm" onClick={() => setActiveTab('evidence')}>
          Review all evidence
        </button>
      </div>
    </section>
  );
}

function MonitorSection({ rec }) {
  const monitor = rec.what_to_monitor || {};
  return (
    <section className="card rec-section">
      <header className="card-header"><h3 className="card-title">5 · What to monitor</h3></header>
      <div className="card-body">
        <div className="rec-block">
          <h4 className="rec-block-title">Watch for</h4>
          <ul className="reason-list">
            {(monitor.watch_for || []).map((w) => <li key={w}>{w}</li>)}
          </ul>
        </div>
        <div className="rec-block rec-block-alert">
          <h4 className="rec-block-title">Seek care immediately if</h4>
          <ul className="reason-list">
            {(monitor.seek_care_if || []).map((w) => <li key={w}>{w}</li>)}
          </ul>
        </div>
        {monitor.reassess_timeframe && (
          <p className="small muted"><strong>Reassess:</strong> {monitor.reassess_timeframe}</p>
        )}
      </div>
    </section>
  );
}

export default function Recommendations() {
  const { effectiveAssessment: a, setActiveTab } = useAssessment();
  if (!a || a.status === 'empty') return <NoAssessment />;

  const rec = a.recommendation || {};
  const safety = a.safety_validation || {};
  const evidence = a.evidence || {};
  const external = a.external_delivery || {};
  const hasStructured = Boolean(rec.what_was_found && rec.next_steps);

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h2>Recommendations</h2>
          <p className="page-subtitle">Assessment <span className="mono">{a.assessment_id}</span></p>
        </div>
        <div className="page-actions">
          <span className={`badge ${safety.recommendation_allowed === false ? 'badge-red' : 'badge-yellow'}`}>
            {safety.validation_status || 'NOT_RUN'}
          </span>
        </div>
      </div>

      <section className="card next-step-card">
        <div className="card-body">
          <span className="panel-label">Recommended action</span>
          <p className="next-step">{rec.next_step || 'No recommendation was produced.'}</p>
          <p className="small muted">{rec.reason}</p>
          <div className="chip-row">
            <span className={`badge risk-badge risk-${(rec.risk_level || a.risk_level || 'low').toLowerCase()}`}>
              Risk {rec.risk_level || a.risk_level}
            </span>
            <span className="chip chip-muted">Decision support only — not a diagnosis</span>
          </div>
          <div className="workflow-actions">
            <button className="btn btn-ghost btn-sm" onClick={() => setActiveTab('evidence')}>
              Review the evidence
            </button>
            <button className="btn btn-ghost btn-sm" onClick={() => setActiveTab('assessment')}>
              Update the record
            </button>
            <button className="btn btn-ghost btn-sm" onClick={() => window.print()}>
              Print this recommendation
            </button>
          </div>
        </div>
      </section>

      {hasStructured && (
        <div className="rec-sections">
          <FoundSection rec={rec} a={a} />
          <MattersSection rec={rec} setActiveTab={setActiveTab} />
          <NextStepsSection rec={rec} />
          <WhySection rec={rec} evidence={evidence} setActiveTab={setActiveTab} />
          <MonitorSection rec={rec} />
        </div>
      )}

      <div className="grid grid-2">
        <section className="card">
          <header className="card-header">
            <h3 className="card-title">Safety validation</h3>
            <span className="badge badge-muted">{safety.validation_status || 'NOT_RUN'}</span>
          </header>
          <div className="card-body">
            <ul className="check-list">
              {(safety.checks || []).map((c) => (
                <li key={c.check} className={`check-${(c.status || '').toLowerCase()}`}>
                  <span className="check-mark">{c.status === 'PASS' ? '✓' : c.status === 'ESCALATE' ? '!' : '·'}</span>
                  <span>{CHECK_LABELS[c.check] || c.check}</span>
                  <span className="check-status">{c.status}</span>
                </li>
              ))}
            </ul>
            {(safety.warnings || []).map((w) => <p key={w} className="warning-note">{w}</p>)}
          </div>
        </section>

        <section className="card">
          <header className="card-header"><h3 className="card-title">How this was grounded</h3></header>
          <div className="card-body">
            <p className="small">{rec.evidence_note}</p>
            <p className="small">{rec.possible_conditions_summary}</p>
            <div className="kv-row">
              <span className="kv-key">Evidence documents</span>
              <span className="kv-value">{evidence.total_retrieved ?? (evidence.documents || []).length}</span>
            </div>
            <div className="kv-row">
              <span className="kv-key">Medication check</span>
              <span className="kv-value small">{rec.medication_info?.note || '—'}</span>
            </div>
            <button className="btn btn-ghost btn-sm" onClick={() => setActiveTab('evidence')}>
              Review the evidence
            </button>
          </div>
        </section>
      </div>

      <section className="card">
        <header className="card-header"><h3 className="card-title">Safety notes</h3></header>
        <div className="card-body">
          <ul className="reason-list">
            {(rec.safety_notes || []).map((n) => <li key={n}>{n}</li>)}
          </ul>
          <div className="note-box">
            <strong>External delivery:</strong> {external.note || 'Not configured. Alerts are recorded internally only.'}
          </div>
        </div>
      </section>

      <p className="disclaimer">{a.disclaimer}</p>
    </div>
  );
}
