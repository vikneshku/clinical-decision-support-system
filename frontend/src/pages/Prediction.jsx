import { useAssessment } from '../contexts/AssessmentContext';

function NoAssessment() {
  const { setActiveTab } = useAssessment();
  return (
    <div className="page">
      <div className="page-header">
        <div><h2>Prediction</h2><p className="page-subtitle">Condition ranking from the recorded symptoms.</p></div>
      </div>
      <div className="card empty-state">
        <div className="empty-icon">⧉</div>
        <h3 className="empty-title">Nothing to rank yet</h3>
        <p className="empty-text">Run an assessment first — the prediction strategy is chosen automatically from the data you provide.</p>
        <button className="btn btn-primary" onClick={() => setActiveTab('assessment')}>Go to assessment</button>
      </div>
    </div>
  );
}

export default function Prediction() {
  const { effectiveAssessment: a, setActiveTab } = useAssessment();
  if (!a || a.status === 'empty') return <NoAssessment />;

  const p = a.prediction || {};
  const conditions = p.possible_conditions || [];
  const model = a.model_selection || {};
  const status = p.status;
  const contributing = p.contributing_features || (a.symptoms || []).map((s) => (typeof s === 'string' ? s : s.label));
  const uncertainty = p.uncertainty || {};
  const missing = a.missing_information || [];

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h2>Prediction</h2>
          <p className="page-subtitle">Assessment <span className="mono">{a.assessment_id}</span></p>
        </div>
        <div className="page-actions">
          <button className="btn btn-ghost btn-sm" onClick={() => setActiveTab('evidence')}>See evidence</button>
        </div>
      </div>

      {missing.length > 0 && status === 'insufficient_data' && (
        <section className="card completeness-card">
          <header className="card-header">
            <div>
              <h3 className="card-title">This ranking is blocked on missing details</h3>
              <p className="muted small">The model refuses to invent scores from incomplete input</p>
            </div>
            <button className="btn btn-primary btn-sm" onClick={() => setActiveTab('assessment')}>
              Add missing details
            </button>
          </header>
          <div className="card-body">
            <ul className="missing-list">
              {missing.map((m) => <li key={m}>{m}</li>)}
            </ul>
          </div>
        </section>
      )}

      <section className="card">
        <header className="card-header">
          <div>
            <h3 className="card-title">Selected model</h3>
            <p className="muted small">{model.display_name || model.strategy || 'Not selected'}</p>
          </div>
          <span className="badge badge-yellow">Factory pattern</span>
        </header>
        <div className="card-body">
          <p className="small">{model.reason}</p>
          <details className="collapsible">
            <summary>Technical details</summary>
            <div className="collapsible-body">
              <div className="kv-row"><span className="kv-key">Display name</span><span className="kv-value">{model.display_name}</span></div>
              <div className="kv-row"><span className="kv-key">Strategy class</span><span className="kv-value mono">{model.technical_name}</span></div>
              <div className="kv-row"><span className="kv-key">Pattern</span><span className="kv-value">{model.pattern} · {model.factory_class}</span></div>
            </div>
          </details>
        </div>
      </section>

      {status === 'ok' && conditions.length > 0 && (
        <section className="card">
          <header className="card-header">
            <div>
              <h3 className="card-title">Condition ranking</h3>
              <p className="muted small">Relative ranking of this prototype's modelled conditions</p>
            </div>
            <span className="badge badge-muted">Demo heuristic</span>
          </header>
          <div className="card-body">
            <div className="bar-list">
              {conditions.map((c) => (
                <div key={c.condition} className="bar-row">
                  <div className="bar-meta">
                    <span className="bar-label">{c.condition}</span>
                    <span className="bar-value">{c.score}%</span>
                  </div>
                  <div className="bar-track"><div className="bar-fill" style={{ width: `${Math.max(3, c.score)}%` }} /></div>
                </div>
              ))}
            </div>
            <p className="score-basis">{p.score_basis}</p>
          </div>
        </section>
      )}

      {status === 'insufficient_data' && (
        <section className="card">
          <header className="card-header">
            <div>
              <h3 className="card-title">No ranking produced</h3>
              <p className="muted small">The input did not meet the minimum requirement</p>
            </div>
            <span className="badge badge-muted">Not run</span>
          </header>
          <div className="card-body">
            <ul className="reason-list">
              {(p.reasons || []).map((r) => <li key={r}>{r}</li>)}
            </ul>
            <p className="small muted">No condition scores are shown because inventing a ranking from insufficient data would be misleading.</p>
            <button className="btn btn-primary btn-sm" onClick={() => setActiveTab('assessment')}>Add more detail</button>
          </div>
        </section>
      )}

      <div className="grid grid-2">
        <section className="card">
          <header className="card-header"><h3 className="card-title">Contributing features</h3></header>
          <div className="card-body">
            <div className="chip-row">
              {contributing.length
                ? contributing.map((f) => <span key={f} className="chip chip-yellow">{String(f).replace(/_/g, ' ')}</span>)
                : <span className="muted">None recorded.</span>}
            </div>
            {p.reasons && (
              <ul className="reason-list">
                {p.reasons.map((r) => <li key={r}>{r}</li>)}
              </ul>
            )}
          </div>
        </section>

        <section className="card">
          <header className="card-header"><h3 className="card-title">Uncertainty</h3></header>
          <div className="card-body">
            <div className="kv-row"><span className="kv-key">Status</span><span className="kv-value">{status === 'ok' ? 'Ranking produced' : 'Not run'}</span></div>
            <div className="kv-row"><span className="kv-key">Model note</span><span className="kv-value">{p.model_info?.status || '—'}</span></div>
            <ul className="reason-list">
              {Object.entries(uncertainty).map(([key, value]) => (
                <li key={key}>{key.replace(/_/g, ' ')}: {value ? 'yes' : 'no'}</li>
              ))}
            </ul>
            <p className="small muted">{p.model_info?.note}</p>
          </div>
        </section>
      </div>

      <p className="disclaimer">{a.disclaimer}</p>
    </div>
  );
}
