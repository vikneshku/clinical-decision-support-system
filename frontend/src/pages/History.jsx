import { useState, useEffect, useCallback } from 'react';
import { useAssessment } from '../contexts/AssessmentContext';
import { getHistory, getAssessmentDetail } from '../services/api';

const DISPLAY_NAMES = {
  RandomForestPredictionStrategy: 'Random Forest',
  XGBoostPredictionStrategy: 'Gradient Boosting',
  NeuralNetworkPredictionStrategy: 'Neural Network',
  LLMReasoningStrategy: 'LLM Reasoning',
};

function displayName(technical) {
  return DISPLAY_NAMES[technical] || technical || 'Not selected';
}

export default function History() {
  const {
    setAssessment, setActiveTab, currentAssessment, viewRecord, viewedAssessment,
  } = useAssessment();
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState(null);
  const [search, setSearch] = useState('');

  const loadHistory = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getHistory(50);
      setHistory(data.history || []);
    } catch {
      setHistory([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadHistory(); }, [loadHistory]);

  const handleSelect = async (assessmentId) => {
    try {
      const detail = await getAssessmentDetail(assessmentId);
      setSelected(detail);
    } catch {
      setSelected(null);
    }
  };

  /* Open for reading across the app without touching the live conversation
     or the assessment currently being worked on. */
  const handleOpen = () => {
    if (!selected) return;
    viewRecord(selected);
    setActiveTab('dashboard');
  };

  /* Explicitly make a past record the working "current" assessment. */
  const handleUseAsCurrent = () => {
    if (!selected) return;
    setAssessment(selected);
    setActiveTab('dashboard');
  };

  const filtered = history.filter((h) => {
    const term = search.trim().toLowerCase();
    if (!term) return true;
    return (h.assessment_id || '').toLowerCase().includes(term)
      || (h.top_prediction || '').toLowerCase().includes(term)
      || (h.risk_level || '').toLowerCase().includes(term);
  });

  const isCurrent = selected && currentAssessment?.assessment_id === selected.assessment_id;
  const isViewed = selected && viewedAssessment?.assessment_id === selected.assessment_id;

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h2>History</h2>
          <p className="page-subtitle">Every saved assessment with its full workflow state</p>
        </div>
        <div className="page-actions">
          <input
            className="search-input"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search id, risk, condition…"
          />
          <button className="btn btn-ghost btn-sm" onClick={loadHistory}>Refresh</button>
        </div>
      </div>

      <div className="history-layout">
        <section className="card history-list-card">
          <header className="card-header">
            <h3 className="card-title">Saved assessments</h3>
            <span className="badge badge-muted">{filtered.length}</span>
          </header>
          <div className="card-body">
            {loading ? (
              <p className="muted">Loading…</p>
            ) : filtered.length === 0 ? (
              <div className="empty-state inline">
                <p className="empty-text">
                  {history.length === 0
                    ? 'No assessments recorded yet. Run one from the Assessment tab.'
                    : 'Nothing matches that search.'}
                </p>
              </div>
            ) : (
              <ul className="history-list">
                {filtered.map((h) => (
                  <li key={h.assessment_id}>
                    <button
                      className={`history-row ${selected?.assessment_id === h.assessment_id ? 'active' : ''}`}
                      onClick={() => handleSelect(h.assessment_id)}
                    >
                      <span className="history-id mono">{h.assessment_id}</span>
                      <span className={`risk-badge risk-${(h.risk_level || 'low').toLowerCase()}`}>
                        {h.risk_level}
                      </span>
                      <span className="history-top">{h.top_prediction}</span>
                      <span className="history-meta small muted">
                        {h.symptom_count} symptom{h.symptom_count === 1 ? '' : 's'} · {h.created_at}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>

        <section className="card detail-panel">
          {!selected ? (
            <div className="empty-state inline">
              <p className="empty-text">Select an assessment to inspect it.</p>
            </div>
          ) : (
            <>
              <header className="card-header">
                <div>
                  <h3 className="card-title mono">{selected.assessment_id}</h3>
                  <p className="muted small">{selected.created_at}</p>
                </div>
                <div className="page-actions">
                  <span className={`risk-badge risk-${(selected.risk_level || 'low').toLowerCase()}`}>
                    {selected.risk_level}
                  </span>
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={handleOpen}
                    title="View this record across the app without changing your current assessment"
                  >
                    {isViewed ? 'Viewing' : 'Open'}
                  </button>
                  <button
                    className="btn btn-primary btn-sm"
                    onClick={handleUseAsCurrent}
                    disabled={isCurrent}
                    title="Make this the assessment shown as 'current'"
                  >
                    {isCurrent ? 'Current' : 'Use as current'}
                  </button>
                </div>
              </header>
              <div className="card-body detail-grid">
                <div>
                  <div className="panel-label">Symptoms</div>
                  <div className="chip-row">
                    {(selected.symptoms || []).map((s) => (
                      <span key={s} className="chip chip-yellow">{String(s).replace(/_/g, ' ')}</span>
                    ))}
                  </div>
                </div>
                <div>
                  <div className="panel-label">Prediction</div>
                  {(selected.prediction?.possible_conditions || []).length ? (
                    selected.prediction.possible_conditions.slice(0, 3).map((c) => (
                      <div key={c.condition} className="kv-row">
                        <span className="kv-key">{c.condition}</span>
                        <span className="kv-value mono">{c.score ?? c.probability}%</span>
                      </div>
                    ))
                  ) : (
                    <p className="muted small">
                      {selected.prediction?.status === 'insufficient_data'
                        ? 'Not run — insufficient data.'
                        : 'No ranking stored.'}
                    </p>
                  )}
                </div>
                <div>
                  <div className="panel-label">Model</div>
                  <p className="small">{displayName(selected.selected_strategy)}</p>
                  <p className="small muted">{selected.selection_reason}</p>
                </div>
                <div>
                  <div className="panel-label">Evidence</div>
                  <p className="small">
                    {(selected.evidence?.documents || []).length} document(s)
                    {selected.evidence?.status === 'no_relevant_evidence' ? ' · none relevant' : ''}
                  </p>
                  <div className="panel-label">Alerts</div>
                  <p className="small">{(selected.alerts || []).length} internal record(s)</p>
                </div>
              </div>
              <footer className="card-footer history-footer">
                <span className="small muted">
                  Opening a record for reading never overwrites the live conversation.
                </span>
              </footer>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
