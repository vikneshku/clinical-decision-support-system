import { useAssessment } from '../contexts/AssessmentContext';

const tabs = [
  { id: 'assessment', label: 'Assessment' },
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'prediction', label: 'Prediction' },
  { id: 'evidence', label: 'Evidence' },
  { id: 'recommendations', label: 'Recommendations' },
  { id: 'alerts', label: 'Alerts' },
  { id: 'history', label: 'History' },
  { id: 'clinician', label: 'Clinician Mode' },
];

const ALWAYS_AVAILABLE = ['assessment', 'history', 'alerts'];

export default function Navbar() {
  const {
    activeTab, setActiveTab, effectiveAssessment, convState, isLiveDraft, isViewingHistory,
  } = useAssessment();
  /* The live draft unlocks every tab — all of them read the same shared record. */
  const hasAssessment = !!effectiveAssessment;
  const risk = effectiveAssessment?.risk_level;

  return (
    <nav className="navbar">
      <div className="navbar-inner">
        <div className="navbar-brand">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
              <path d="M12 4v16M4 12h16" />
            </svg>
          </span>
          <div className="brand-copy">
            <span className="brand-title">Clinical Decision Support</span>
            <span className="brand-subtitle">Evidence-grounded assessment assistant</span>
          </div>
        </div>

        <div className="navbar-tabs" role="tablist">
          {tabs.map((tab) => {
            const locked = !hasAssessment && !ALWAYS_AVAILABLE.includes(tab.id);
            return (
              <button
                key={tab.id}
                role="tab"
                aria-selected={activeTab === tab.id}
                className={`tab-btn ${activeTab === tab.id ? 'active' : ''}`}
                onClick={() => setActiveTab(tab.id)}
                disabled={locked}
                title={locked ? 'Describe your symptoms first' : undefined}
              >
                {tab.label}
              </button>
            );
          })}
        </div>

        <div className="navbar-status">
          {convState && (
            <span className="status-pill" title="Conversation session">
              <span className="status-dot" />
              {convState.symptoms?.length || 0} symptom{convState.symptoms?.length === 1 ? '' : 's'}
            </span>
          )}
          {hasAssessment ? (
            <>
              <span className={`risk-badge risk-${(risk || 'low').toLowerCase()}`}>{risk}</span>
              <span className="assessment-id mono" title={isViewingHistory ? 'Viewing a saved record' : isLiveDraft ? 'Live draft — not saved' : 'Saved assessment'}>
                {isLiveDraft ? 'live draft' : effectiveAssessment.assessment_id}
              </span>
            </>
          ) : (
            <span className="status-pill status-idle">No assessment yet</span>
          )}
        </div>
      </div>
    </nav>
  );
}
