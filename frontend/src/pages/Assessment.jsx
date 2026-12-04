import { useState, useRef, useEffect } from 'react';
import { useAssessment } from '../contexts/AssessmentContext';

const STAGE_LABELS = {
  symptom_extraction: 'Symptom extraction',
  context_extraction: 'Context extraction',
  risk_screening: 'Risk screening',
  prediction: 'Prediction',
  evidence_retrieval: 'Evidence retrieval',
  recommendation: 'Recommendation',
  safety_validation: 'Safety validation',
};

function Chip({ children, tone = 'default' }) {
  return <span className={`chip chip-${tone}`}>{children}</span>;
}

function Row({ label, value, tone }) {
  return (
    <div className="kv-row">
      <span className="kv-key">{label}</span>
      <span className={`kv-value ${tone ? `text-${tone}` : ''}`}>
        {value === null || value === undefined || value === '' || value === 'not_specified'
          ? <span className="muted">Not answered</span>
          : value}
      </span>
    </div>
  );
}

export default function Assessment() {
  const {
    messages, sendMessage, conversationLoading, suggestions, convState,
    runAssessment, restartConversation, loading, setActiveTab, error, sessionId,
  } = useAssessment();
  const [input, setInput] = useState('');
  const [running, setRunning] = useState(false);
  const [confirmNew, setConfirmNew] = useState(false);
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages, conversationLoading]);

  const handleSend = async (textOverride) => {
    const text = (textOverride ?? input).trim();
    if (!text || conversationLoading) return;
    setInput('');
    await sendMessage(text);
  };

  const handleNewConversation = async () => {
    setConfirmNew(false);
    setInput('');
    await restartConversation();
  };

  const handleRun = async () => {
    setRunning(true);
    try {
      await runAssessment();
      setActiveTab('dashboard');
    } catch {
      /* error surfaced through context */
    } finally {
      setRunning(false);
    }
  };

  const symptoms = convState?.symptoms || [];
  const negatives = convState?.negative_symptoms || [];
  const missing = convState?.missing_information || [];
  const ready = convState?.ready;
  const emergency = convState?.emergency || [];
  const progress = convState?.stage_progress || {};

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h2>Symptom assessment</h2>
          <p className="page-subtitle">
            Describe what you are feeling — the assistant asks only what it still needs.
          </p>
        </div>
        <div className="page-actions">
          {confirmNew ? (
            <span className="confirm-new">
              <span className="small">Clear this conversation?</span>
              <button className="btn btn-primary btn-sm" onClick={handleNewConversation}>
                Yes, new conversation
              </button>
              <button className="btn btn-ghost btn-sm" onClick={() => setConfirmNew(false)}>
                Cancel
              </button>
            </span>
          ) : (
            <button
              className="btn btn-ghost btn-sm"
              onClick={() => setConfirmNew(true)}
              title="Start a fresh conversation and clear the old messages"
            >
              New conversation
            </button>
          )}
          <button
            className="btn btn-primary"
            onClick={handleRun}
            disabled={!ready || running || loading}
            title={ready ? 'Run the full pipeline' : 'Answer the required questions first'}
          >
            {running || loading ? 'Running…' : 'Run assessment'}
          </button>
        </div>
      </div>

      <div className="assessment-layout">
        <section className="card chat-card">
          <header className="card-header chat-header">
            <div>
              <h3 className="card-title">Clinical assistant</h3>
              <p className="muted small">
                Session <span className="mono">{sessionId ? sessionId.slice(0, 8) : '…'}</span>
                {' · '}stateful intake, questions are never repeated
              </p>
            </div>
            <div className="chat-header-actions">
              <span className={`badge ${ready ? 'badge-green' : 'badge-yellow'}`}>
                {ready ? 'Ready to assess' : 'Gathering information'}
              </span>
              {confirmNew ? (
                <span className="confirm-new">
                  <button className="btn btn-primary btn-sm" onClick={handleNewConversation}>
                    Yes, clear it
                  </button>
                  <button className="btn btn-ghost btn-sm" onClick={() => setConfirmNew(false)}>
                    Cancel
                  </button>
                </span>
              ) : (
                <button
                  className="btn btn-ghost btn-sm"
                  onClick={() => setConfirmNew(true)}
                  title="Clear the old conversation and start fresh"
                >
                  New conversation
                </button>
              )}
            </div>
          </header>

          <div className="chat-messages" role="log" aria-live="polite">
            {messages.length === 0 && (
              <div className="chat-empty">
                <p>Start by describing your symptoms.</p>
              </div>
            )}
            {messages.map((msg, i) => (
              <div key={msg.timestamp || i} className={`chat-message ${msg.role}`}>
                <div className="chat-avatar" aria-hidden="true">
                  {msg.role === 'assistant' ? '⚕' : 'You'}
                </div>
                <div className="chat-bubble">{msg.content}</div>
              </div>
            ))}
            {conversationLoading && (
              <div className="chat-message assistant">
                <div className="chat-avatar" aria-hidden="true">⚕</div>
                <div className="chat-bubble typing"><span /><span /><span /></div>
              </div>
            )}
            <div ref={endRef} />
          </div>

          {suggestions.length > 0 && (
            <div className="chat-suggestions">
              {suggestions.map((s) => (
                <button key={s} className="chip chip-suggestion" onClick={() => handleSend(s)}>
                  {s}
                </button>
              ))}
            </div>
          )}

          {error && <div className="inline-error">{error}</div>}

          <div className="chat-input">
            <textarea
              rows={2}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend(); }
              }}
              placeholder="e.g. I have had a fever and dry cough for 3 days, getting worse"
              disabled={conversationLoading}
            />
            <button
              className="btn btn-primary"
              onClick={() => handleSend()}
              disabled={conversationLoading || !input.trim()}
            >
              Send
            </button>
          </div>
        </section>

        <aside className="card panel-card">
          <header className="card-header">
            <h3 className="card-title">Structured assessment</h3>
            <span className="badge badge-muted">{convState?.stage || 'opening'}</span>
          </header>

          <div className="panel-body">
            {emergency.length > 0 && (
              <div className="emergency-banner" role="alert">
                <strong>Possible emergency:</strong> {emergency[0].description}
                <span className="small"> Contact your local emergency number now if this is real.</span>
              </div>
            )}

            <div className="panel-section">
              <div className="panel-label">Symptoms</div>
              {symptoms.length > 0 ? (
                <>
                  <div className="chip-row">
                    {symptoms.map((s) => (
                      <Chip key={s.id} tone="yellow">
                        {s.label}
                        {convState?.symptom_originals?.[s.id]
                          ? <span className="chip-original"> “{convState.symptom_originals[s.id]}”</span>
                          : null}
                      </Chip>
                    ))}
                    {negatives.map((s) => <Chip key={s.id} tone="muted">No {s.label.toLowerCase()}</Chip>)}
                  </div>
                  <p className="small muted" style={{ marginTop: '6px' }}>
                    Your original wording is kept alongside each normalized name.
                  </p>
                </>
              ) : (
                <p className="muted small">No symptoms recorded yet.</p>
              )}
            </div>

            <div className="panel-section">
              <div className="panel-label">Clinical detail</div>
              <Row label="Duration" value={convState?.duration_text
                || (convState?.duration_days ? `${convState.duration_days} day(s)` : null)} />
              <Row label="Severity" value={convState?.severity} />
              <Row label="Trend" value={convState?.progression} />
              <Row label="Body location" value={(convState?.body_locations || []).join(', ') || null} />
            </div>

            <div className="panel-section">
              <div className="panel-label">Patient</div>
              <Row label="Name" value={convState?.patient_name} />
              <Row label="Age" value={convState?.age} />
              <Row label="Sex" value={convState?.sex} />
              <Row label="Conditions" value={(convState?.existing_conditions || []).join(', ') || null} />
              <Row label="Medications" value={(convState?.medications || []).join(', ') || null} />
              <Row label="Allergies" value={(convState?.allergies || []).join(', ') || null} />
            </div>

            <div className="panel-section">
              <div className="panel-label">Warning-sign screen</div>
              <Row
                label="Status"
                value={convState?.risk_screening?.status === 'screened'
                  ? 'Screened — no red flags recorded'
                  : convState?.risk_screening?.status || 'pending'}
                tone={convState?.risk_screening?.status === 'screened' ? 'green' : 'muted'}
              />
            </div>

            <div className="panel-section">
              <div className="panel-label">Pipeline progress</div>
              <ul className="stage-list">
                {Object.entries(progress).map(([key, state]) => (
                  <li key={key} className={`stage-item stage-${state}`}>
                    <span className="stage-dot" />
                    {STAGE_LABELS[key] || key}
                  </li>
                ))}
              </ul>
            </div>

            {(missing.length > 0 || convState?.unknown_fields?.length > 0) && (
              <div className="panel-section">
                <div className="panel-label">Still needed</div>
                <ul className="missing-list">
                  {missing.map((m) => <li key={m}>{m}</li>)}
                  {(convState?.unknown_fields || []).map((f) => (
                    <li key={f} className="muted">{f} — recorded as unknown</li>
                  ))}
                </ul>
              </div>
            )}

            {(convState?.notes || []).length > 0 && (
              <div className="panel-section">
                <div className="panel-label">Corrections applied</div>
                <ul className="missing-list">
                  {convState.notes.map((n) => <li key={n}>{n}</li>)}
                </ul>
              </div>
            )}

            <button
              className="btn btn-primary btn-block"
              onClick={handleRun}
              disabled={!ready || running || loading}
            >
              {running || loading ? 'Running pipeline…' : 'Run assessment'}
            </button>
            <p className="muted small center">
              {ready
                ? 'All required fields are complete.'
                : 'Answer the remaining questions to unlock the pipeline.'}
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}
