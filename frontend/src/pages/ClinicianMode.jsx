import { useEffect, useState } from 'react';
import { useAssessment } from '../contexts/AssessmentContext';
import { getStrategies } from '../services/api';

const STAGE_LABELS = {
  symptom_extraction: 'Stage 1 · Symptom extraction',
  context_extraction: 'Stage 2 · Context extraction',
  risk_screening: 'Stage 3 · Risk screening',
  model_selection: 'Stage 4 · Model selection',
  prediction: 'Stage 5 · Prediction',
  evidence_retrieval: 'Stage 6 · Evidence retrieval',
  recommendation: 'Stage 7 · Recommendation',
  safety_validation: 'Stage 8 · Safety validation',
};

const PATTERNS = [
  { name: 'Prompt chaining', detail: 'Ordered stages, each with its own input contract and failure state.' },
  { name: 'Factory', detail: 'PredictionEngineFactory picks a strategy from capabilities and data availability.' },
  { name: 'Strategy', detail: 'Interchangeable prediction strategies behind one interface.' },
  { name: 'Repository', detail: 'SQLite persistence for assessments, patients, alerts, conversations.' },
  { name: 'Observer', detail: 'Risk transitions notify patient, clinician and emergency observers.' },
  { name: 'RAG', detail: 'Keyword retrieval over a bundled knowledge base with a score threshold.' },
  { name: 'Tool use', detail: 'Named clinical tools (extraction, risk, retrieval) invoked by name.' },
];

function Json({ data }) {
  return <pre className="code-block">{JSON.stringify(data, null, 2)}</pre>;
}

export default function ClinicianMode() {
  const { effectiveAssessment: a, convState, sessionId, assessmentResult } = useAssessment();
  const [strategies, setStrategies] = useState([]);

  useEffect(() => {
    getStrategies().then((d) => setStrategies(d.strategies || [])).catch(() => setStrategies([]));
  }, []);

  if (!a) {
    return (
      <div className="page">
        <div className="page-header">
          <div><h2>Clinician mode</h2><p className="page-subtitle">Internal pipeline and technical detail</p></div>
        </div>
        <div className="card empty-state">
          <div className="empty-icon">⌘</div>
          <h3 className="empty-title">No assessment loaded</h3>
          <p className="empty-text">Run an assessment to inspect the pipeline stages, model selection and raw outputs.</p>
        </div>
      </div>
    );
  }

  const stages = a.stages_completed || [];
  const model = a.model_selection || {};
  const result = assessmentResult?.assessment_id === a.assessment_id ? assessmentResult : a;

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h2>Clinician mode</h2>
          <p className="page-subtitle">Technical view of <span className="mono">{a.assessment_id}</span></p>
        </div>
        <div className="page-actions">
          <span className="badge badge-yellow">Internal</span>
        </div>
      </div>

      <section className="card">
        <header className="card-header"><h3 className="card-title">Pipeline stages</h3></header>
        <div className="card-body">
          <ul className="stage-timeline">
            {Object.entries(STAGE_LABELS).map(([key, label]) => {
              const done = stages.includes(key);
              return (
                <li key={key} className={done ? 'done' : 'pending'}>
                  <span className="stage-dot" />
                  <span>{label}</span>
                  <span className="stage-status">{done ? 'completed' : 'not run'}</span>
                </li>
              );
            })}
          </ul>
          {result.failed_stage && (
            <div className="note-box">
              Failed at <span className="mono">{result.failed_stage}</span>: {result.pipeline_error || 'unknown error'}
            </div>
          )}
        </div>
      </section>

      <div className="grid grid-2">
        <section className="card">
          <header className="card-header">
            <h3 className="card-title">Model selection</h3>
            <span className="badge badge-muted">{model.pattern}</span>
          </header>
          <div className="card-body">
            <div className="kv-row"><span className="kv-key">Display name</span><span className="kv-value">{model.display_name}</span></div>
            <div className="kv-row"><span className="kv-key">Technical name</span><span className="kv-value mono">{model.technical_name}</span></div>
            <div className="kv-row"><span className="kv-key">Factory</span><span className="kv-value mono">{model.factory_class}</span></div>
            <p className="small">{model.reason}</p>
          </div>
        </section>

        <section className="card">
          <header className="card-header"><h3 className="card-title">Available strategies</h3></header>
          <div className="card-body">
            {strategies.map((s) => (
              <div key={s.name} className={`strategy-row ${s.technical_name === model.technical_name ? 'selected' : ''}`}>
                <span className="strategy-name">{s.display_name}</span>
                <span className="mono small muted">{s.technical_name}</span>
                <span className="chip-row">
                  {(s.capabilities || []).map((c) => <span key={c} className="chip chip-muted">{c}</span>)}
                </span>
              </div>
            ))}
            {!strategies.length && <p className="muted small">Strategy registry unavailable.</p>}
          </div>
        </section>
      </div>

      <div className="grid grid-2">
        <section className="card">
          <header className="card-header"><h3 className="card-title">Conversation state</h3></header>
          <div className="card-body">
            <div className="kv-row"><span className="kv-key">Session</span><span className="kv-value mono">{sessionId || '—'}</span></div>
            <div className="kv-row"><span className="kv-key">Stage</span><span className="kv-value">{convState?.stage || '—'}</span></div>
            <div className="kv-row"><span className="kv-key">Completion</span><span className="kv-value">{convState?.completion_status || '—'}</span></div>
            <details className="collapsible">
              <summary>Raw state</summary>
              <div className="collapsible-body"><Json data={convState} /></div>
            </details>
          </div>
        </section>

        <section className="card">
          <header className="card-header"><h3 className="card-title">Raw prediction output</h3></header>
          <div className="card-body">
            <details className="collapsible" open>
              <summary>prediction</summary>
              <div className="collapsible-body"><Json data={a.prediction} /></div>
            </details>
          </div>
        </section>
      </div>

      <div className="grid grid-2">
        <section className="card">
          <header className="card-header"><h3 className="card-title">Safety validation</h3></header>
          <div className="card-body">
            <Json data={a.safety_validation} />
          </div>
        </section>

        <section className="card">
          <header className="card-header"><h3 className="card-title">Observer events</h3></header>
          <div className="card-body">
            <Json data={{ transitions: a.risk_transitions, notifications: a.alerts }} />
          </div>
        </section>
      </div>

      <section className="card">
        <header className="card-header"><h3 className="card-title">Design patterns in use</h3></header>
        <div className="card-body">
          <div className="pattern-grid">
            {PATTERNS.map((p) => (
              <div key={p.name} className="pattern-card">
                <span className="pattern-name">{p.name}</span>
                <span className="pattern-detail small muted">{p.detail}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      <p className="disclaimer">{a.disclaimer}</p>
    </div>
  );
}
