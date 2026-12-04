import { useState, useEffect } from 'react';
import { useAssessment } from '../contexts/AssessmentContext';
import { resolveSymptoms, resolveSymptom, searchImage, loadManifest } from '../utils/illustrations';

const RISK_COPY = {
  LOW: 'No urgent indicators. Monitor and follow up if things change.',
  MODERATE: 'Some concerning features. Arrange a clinical review.',
  HIGH: 'Significant risk features. Seek prompt medical assessment.',
  CRITICAL: 'Emergency features detected. Seek immediate care.',
};

const STAGE_LABELS = {
  symptom_extraction: 'Symptom extraction',
  context_extraction: 'Context extraction',
  risk_screening: 'Risk screening',
  model_selection: 'Model selection',
  prediction: 'Prediction',
  evidence_retrieval: 'Evidence retrieval',
  recommendation: 'Recommendation',
  safety_validation: 'Safety validation',
};

const CATEGORY_REGIONS = [
  { key: 'neurological', region: 'head', label: 'Neurological' },
  { key: 'ophthalmological', region: 'eyes', label: 'Eye' },
  { key: 'ent', region: 'throat', label: 'ENT' },
  { key: 'respiratory', region: 'chest', label: 'Respiratory' },
  { key: 'cardiovascular', region: 'chest', label: 'Cardiovascular' },
  { key: 'gastrointestinal', region: 'abdomen', label: 'Gastrointestinal' },
  { key: 'urological', region: 'abdomen', label: 'Urinary' },
  { key: 'musculoskeletal', region: 'limbs', label: 'Musculoskeletal' },
  { key: 'dermatological', region: 'skin', label: 'Skin' },
  { key: 'systemic', region: 'whole', label: 'Systemic' },
];

function symptomLabel(s) {
  if (typeof s === 'string') return s.replace(/_/g, ' ');
  return s.label || String(s.id || '').replace(/_/g, ' ');
}

function categoryOf(s) {
  if (typeof s === 'object' && s && s.category) return s.category;
  return null;
}

/* Highlight the body regions that match the recorded symptom categories. */
function SymptomMap({ symptoms, categories }) {
  const regionSet = new Set();
  symptoms.forEach((s) => {
    const cat = categoryOf(s);
    if (!cat) return;
    const entry = CATEGORY_REGIONS.find((r) => r.key === cat);
    if (entry) regionSet.add(entry.region);
  });
  (categories || []).forEach((cat) => {
    const entry = CATEGORY_REGIONS.find((r) => r.key === cat);
    if (entry) regionSet.add(entry.region);
  });

  const hot = (region) => (regionSet.has(region) ? '#E8AE00' : '#E5E7EB');
  const hotFill = (region) => (regionSet.has(region) ? 'rgba(232, 174, 0, 0.25)' : 'transparent');

  return (
    <svg viewBox="0 0 120 190" className="symptom-map" role="img"
         aria-label="Body regions matching recorded symptoms">
      <circle cx="60" cy="26" r="17" fill={hotFill('head')} stroke={hot('head')} strokeWidth="2.5" />
      <circle cx="53" cy="24" r="2.6" fill={hot('eyes')} />
      <circle cx="67" cy="24" r="2.6" fill={hot('eyes')} />
      <rect x="52" y="38" width="16" height="10" rx="4" fill={hotFill('throat')} stroke={hot('throat')} strokeWidth="2" />
      <path d="M38 52 Q60 46 82 52 L86 100 Q60 108 34 100 Z" fill={hotFill('chest')} stroke={hot('chest')} strokeWidth="2.5" />
      <path d="M36 100 Q60 108 84 100 L82 138 Q60 146 38 138 Z" fill={hotFill('abdomen')} stroke={hot('abdomen')} strokeWidth="2.5" />
      <line x1="38" y1="56" x2="18" y2="110" stroke={hot('limbs')} strokeWidth="6" strokeLinecap="round" />
      <line x1="82" y1="56" x2="102" y2="110" stroke={hot('limbs')} strokeWidth="6" strokeLinecap="round" />
      <line x1="48" y1="140" x2="42" y2="184" stroke={hot('limbs')} strokeWidth="7" strokeLinecap="round" />
      <line x1="72" y1="140" x2="78" y2="184" stroke={hot('limbs')} strokeWidth="7" strokeLinecap="round" />
      <rect x="20" y="70" width="10" height="22" rx="5" fill={hotFill('skin')} stroke={hot('skin')} strokeWidth="2" />
      <rect x="90" y="70" width="10" height="22" rx="5" fill={hotFill('skin')} stroke={hot('skin')} strokeWidth="2" />
      {regionSet.has('whole') && (
        <rect x="8" y="8" width="104" height="176" rx="14" fill="none" stroke="#E8AE00" strokeWidth="2" strokeDasharray="6 5" />
      )}
    </svg>
  );
}

/* Per-symptom medical illustration, keyed by stable symptom ID. Never renders a
   generic placeholder silently — a missing image shows a visible fallback card. */
function SymptomIllustration({ symptom }) {
  const info = resolveSymptom(symptom);
  const [failed, setFailed] = useState(false);

  if (!info.src || failed) {
    return (
      <figure className="illustration-card illustration-fallback" role="img"
              aria-label={`Illustration unavailable for ${info.label}`}>
        <div className="illustration-missing" aria-hidden="true">⚠</div>
        <figcaption>
          <strong>Illustration unavailable</strong>
          <span className="small muted">{info.label}</span>
          <span className="mono illustration-id">{info.id}</span>
        </figcaption>
      </figure>
    );
  }

  return (
    <figure className="illustration-card">
      <img
        src={info.src}
        alt={`Medical illustration: ${info.label}`}
        onError={() => setFailed(true)}
        loading="lazy"
      />
      <figcaption>
        <span className="illustration-label">{info.label}</span>
        <span className="mono illustration-id">{info.id}</span>
      </figcaption>
    </figure>
  );
}

/* Free-text lookup against the central manifest (heart, back pain, stomach pain…).
   Unmapped queries show the neutral fallback — never an unrelated image. */
function IllustrationSearch() {
  const [query, setQuery] = useState('');
  const [ready, setReady] = useState(false);
  const [result, setResult] = useState(null);
  const [searched, setSearched] = useState(false);

  useEffect(() => { loadManifest().then(() => setReady(true)); }, []);

  const onSearch = (e) => {
    e.preventDefault();
    const q = query.trim();
    if (!q) { setResult(null); setSearched(false); return; }
    setResult(searchImage(q));
    setSearched(true);
  };

  return (
    <div className="illustration-search">
      <form onSubmit={onSearch} className="illustration-search-form">
        <input
          type="search"
          className="search-input"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Look up an illustration: heart, back pain, liver, cough, stomach pain…"
          aria-label="Search medical illustrations"
          disabled={!ready}
        />
        <button type="submit" className="btn btn-ghost btn-sm" disabled={!ready || !query.trim()}>
          Find image
        </button>
      </form>
      {searched && (
        result ? (
          <SymptomIllustration symptom={{ id: result.id, label: result.label, image_file: result.src }} />
        ) : (
          <figure className="illustration-card illustration-fallback" role="img"
                  aria-label={`No illustration found for ${query}`}>
            <div className="illustration-missing" aria-hidden="true">⚠</div>
            <figcaption>
              <strong>No illustration found</strong>
              <span className="small muted">“{query}” is not in the local library</span>
              <span className="mono illustration-id">missing mapping (logged)</span>
            </figcaption>
          </figure>
        )
      )}
    </div>
  );
}

function RecordBadge() {
  const {
    isViewingHistory, isLiveDraft, viewedAssessment, closeViewedRecord,
  } = useAssessment();

  if (isViewingHistory) {
    return (
      <div className="record-banner banner-history">
        <span>
          Viewing saved record <span className="mono">{viewedAssessment?.assessment_id}</span>
          {' '}— the live conversation is untouched.
        </span>
        <button className="btn btn-ghost btn-sm" onClick={closeViewedRecord}>
          Return to current
        </button>
      </div>
    );
  }
  if (isLiveDraft) {
    return (
      <div className="record-banner banner-draft">
        <span>
          <strong>Live draft</strong> — updating as you answer questions. Not saved yet.
        </span>
      </div>
    );
  }
  return null;
}

function EmptyAssessment() {
  const { setActiveTab, convState } = useAssessment();
  const symptoms = convState?.symptoms || [];
  const missing = convState?.missing_information || [];

  if (symptoms.length) {
    return (
      <div className="page">
        <div className="page-header">
          <div>
            <h2>Dashboard</h2>
            <p className="page-subtitle">Your answers are building a shared clinical record.</p>
          </div>
        </div>
        <RecordBadge />
        <div className="card">
          <header className="card-header"><h3 className="card-title">Getting started</h3></header>
          <div className="card-body">
            <p className="small muted">
              {symptoms.length} symptom{symptoms.length === 1 ? '' : 's'} recorded so far.
              Answer the remaining questions, then run the assessment for a full risk,
              prediction and evidence report.
            </p>
            {missing.length > 0 && (
              <ul className="missing-list">
                {missing.map((m) => <li key={m}>{m}</li>)}
              </ul>
            )}
            <button className="btn btn-primary" onClick={() => setActiveTab('assessment')}>
              Continue intake
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h2>Dashboard</h2>
          <p className="page-subtitle">Risk, prediction, evidence and next steps in one view.</p>
        </div>
      </div>
      <div className="card empty-state">
        <div className="empty-icon">◎</div>
        <h3 className="empty-title">No assessment yet</h3>
        <p className="empty-text">
          Describe your symptoms to the assistant, answer the questions it asks, then run the
          assessment. Everything from the pipeline appears here.
        </p>
        <button className="btn btn-primary" onClick={() => setActiveTab('assessment')}>
          Go to assessment
        </button>
      </div>
    </div>
  );
}

export default function Dashboard() {
  const { effectiveAssessment: a, setActiveTab } = useAssessment();
  if (!a || a.status === 'empty') return <EmptyAssessment />;

  const risk = a.risk_level || 'LOW';
  const conditions = a.prediction?.possible_conditions || [];
  const top = conditions[0];
  const symptoms = (a.symptoms || []).map((s) => (typeof s === 'string' ? s : s.label || s.id));
  const symptomObjects = a.symptoms || [];
  const illustrationItems = resolveSymptoms(symptomObjects, a.symptom_details || []);
  const categories = a.patient_context?.complaint_categories || [];
  const stages = a.stages_completed || [];
  const rec = a.recommendation || {};
  const evidence = a.evidence || {};
  const missing = a.missing_information || [];
  const evidenceDocs = evidence.documents || [];
  const strongDocs = evidenceDocs.filter((d) => d.relevance_tier === 'strong').length;

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h2>Dashboard</h2>
          <p className="page-subtitle">
            Assessment <span className="mono">{a.assessment_id}</span>
            {a.session_id ? ' · from your conversation' : ''}
          </p>
        </div>
        <div className="page-actions">
          <button className="btn btn-ghost btn-sm" onClick={() => setActiveTab('clinician')}>
            Technical details
          </button>
          <button className="btn btn-primary btn-sm" onClick={() => setActiveTab('assessment')}>
            {a.preview ? 'Continue intake' : 'New assessment'}
          </button>
        </div>
      </div>

      <RecordBadge />

      {missing.length > 0 && (
        <section className="card completeness-card">
          <header className="card-header">
            <h3 className="card-title">Still needed before this record is complete</h3>
            <button className="btn btn-primary btn-sm" onClick={() => setActiveTab('assessment')}>
              Add missing details
            </button>
          </header>
          <div className="card-body">
            <ul className="missing-list">
              {missing.map((m) => <li key={m}>{m}</li>)}
            </ul>
            {a.intake_question && (
              <p className="small muted">Next question: “{a.intake_question}”</p>
            )}
          </div>
        </section>
      )}

      <div className="grid grid-4">
        <div className="card stat-card">
          <span className="stat-label">Risk level</span>
          <span className={`stat-value risk-text-${risk.toLowerCase()}`}>{risk}</span>
          <span className="stat-hint">{RISK_COPY[risk]}</span>
        </div>
        <div className="card stat-card">
          <span className="stat-label">Risk score</span>
          <span className="stat-value">{Math.round(a.risk_score ?? 0)}</span>
          <span className="stat-hint">Heuristic index (0–100), not a clinical measurement</span>
        </div>
        <div className="card stat-card">
          <span className="stat-label">Symptoms recorded</span>
          <span className="stat-value">{symptoms.length}</span>
          <span className="stat-hint">{symptoms.slice(0, 4).join(', ') || '—'}</span>
        </div>
        <div className="card stat-card">
          <span className="stat-label">Evidence documents</span>
          <span className="stat-value">{evidence.total_retrieved ?? evidenceDocs.length}</span>
          <span className="stat-hint">
            {evidence.status === 'no_relevant_evidence'
              ? 'None relevant in local KB'
              : `${strongDocs} strong match${strongDocs === 1 ? '' : 'es'}`}
          </span>
        </div>
      </div>

      <div className="grid grid-2">
        <section className="card">
          <header className="card-header">
            <h3 className="card-title">Risk assessment</h3>
            <span className={`badge risk-badge risk-${risk.toLowerCase()}`}>{risk}</span>
          </header>
          <div className="card-body">
            <div className="risk-meter">
              <div className="risk-meter-fill" style={{ width: `${Math.min(100, Math.max(4, a.risk_score ?? 0))}%` }} />
            </div>
            <p className="small muted">
              {a.emergency_flags?.length
                ? `Emergency indicators: ${a.emergency_flags.map((f) => (f.description || f.type)).join('; ')}`
                : 'No emergency indicators were recorded for this assessment.'}
            </p>
            <div className="kv-row"><span className="kv-key">Alerts raised</span>
              <span className="kv-value">{(a.alerts || []).length} (recorded internally)</span>
            </div>
            <button className="btn btn-ghost btn-sm" onClick={() => setActiveTab('alerts')}>
              Open alerts
            </button>
          </div>
        </section>

        <section className="card">
          <header className="card-header">
            <h3 className="card-title">Top possible condition</h3>
            <button className="btn btn-ghost btn-sm" onClick={() => setActiveTab('prediction')}>Open</button>
          </header>
          <div className="card-body">
            {top ? (
              <>
                <div className="top-condition">
                  <span className="top-condition-name">{top.condition}</span>
                  <span className="top-condition-score">{top.score}%</span>
                </div>
                <p className="small muted">{a.prediction?.score_basis}</p>
                <div className="bar-track"><div className="bar-fill" style={{ width: `${top.score}%` }} /></div>
              </>
            ) : (
              <p className="muted">
                {a.prediction?.status === 'insufficient_data'
                  ? (a.prediction.reasons || []).join(' ')
                  : 'No condition ranking was produced for this assessment.'}
              </p>
            )}
          </div>
        </section>
      </div>

      <div className="grid grid-2">
        <section className="card">
          <header className="card-header">
            <h3 className="card-title">Symptom map</h3>
            <button className="btn btn-ghost btn-sm" onClick={() => setActiveTab('evidence')}>
              Evidence
            </button>
          </header>
          <div className="card-body symptom-map-row">
            <SymptomMap symptoms={symptomObjects} categories={categories} />
            <div>
              <div className="chip-row">
                {symptoms.length
                  ? symptoms.map((s) => <span key={s} className="chip chip-yellow">{s}</span>)
                  : <span className="muted">No symptoms recorded.</span>}
              </div>
              <p className="small muted" style={{ marginTop: '0.75rem' }}>
                Highlighted regions come from the categories of the symptoms you reported.
              </p>
            </div>
          </div>
          <div className="card-body illustration-grid-wrap">
            <h4 className="section-subtitle">Symptom illustrations</h4>
            <p className="small muted">
              Each image is selected from the stable symptom ID recorded by the
              pipeline — not from free-text guesswork. Educational only; images
              never determine a clinical prediction.
            </p>
            <IllustrationSearch />
            {illustrationItems.length > 0 && (
              <div className="illustration-grid">
                {illustrationItems.map((item) => (
                  <SymptomIllustration key={item.id} symptom={item} />
                ))}
              </div>
            )}
          </div>
        </section>

        <section className="card">
          <header className="card-header">
            <h3 className="card-title">Recommended next step</h3>
            <button className="btn btn-ghost btn-sm" onClick={() => setActiveTab('recommendations')}>Open</button>
          </header>
          <div className="card-body">
            <p className="next-step">{rec.next_step || 'No recommendation produced.'}</p>
            {rec.urgency && <span className="badge badge-yellow">Urgency: {rec.urgency}</span>}
            <p className="small muted">{rec.reason || ''}</p>
          </div>
        </section>
      </div>

      <section className="card">
        <header className="card-header"><h3 className="card-title">Pipeline</h3></header>
        <div className="card-body">
          <div className="pipeline">
            {Object.keys(STAGE_LABELS).map((stage) => {
              const done = stages.includes(stage);
              const live = a.stage_progress?.[stage];
              return (
                <div key={stage} className={`pipeline-step ${done ? 'done' : live === 'in_progress' ? 'active' : 'pending'}`}>
                  <span className="pipeline-dot">{done ? '✓' : live === 'in_progress' ? '◐' : '·'}</span>
                  <span className="pipeline-label">{STAGE_LABELS[stage]}</span>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <p className="disclaimer">{a.disclaimer || 'This is a decision-support assessment, not a confirmed diagnosis.'}</p>
    </div>
  );
}
