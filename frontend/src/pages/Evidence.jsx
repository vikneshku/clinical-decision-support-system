import { useAssessment } from '../contexts/AssessmentContext';

function NoAssessment() {
  const { setActiveTab } = useAssessment();
  return (
    <div className="page">
      <div className="page-header">
        <div><h2>Evidence</h2><p className="page-subtitle">Documents retrieved to ground the recommendation.</p></div>
      </div>
      <div className="card empty-state">
        <div className="empty-icon">☰</div>
        <h3 className="empty-title">No evidence yet</h3>
        <p className="empty-text">Evidence is retrieved after you run an assessment. It searches the bundled local knowledge base only.</p>
        <button className="btn btn-primary" onClick={() => setActiveTab('assessment')}>Go to assessment</button>
      </div>
    </div>
  );
}

export default function Evidence() {
  const { effectiveAssessment: a, setActiveTab } = useAssessment();
  if (!a || a.status === 'empty') return <NoAssessment />;

  const e = a.evidence || {};
  const docs = e.documents || [];
  const empty = e.status === 'no_relevant_evidence' || docs.length === 0;
  const strongCount = docs.filter((d) => d.relevance_tier === 'strong').length;
  const partialCount = docs.filter((d) => d.relevance_tier === 'partial').length;

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h2>Evidence</h2>
          <p className="page-subtitle">Retrieval-augmented grounding from the local knowledge base</p>
        </div>
        <div className="page-actions">
          <span className="badge badge-muted">
            {empty
              ? 'No relevant evidence'
              : `${strongCount} strong · ${partialCount} partial`}
          </span>
        </div>
      </div>

      {!empty && (
        <div className="tier-legend">
          <span className="tier-legend-item"><span className="badge tier-strong">Strong</span> wording matches this presentation</span>
          <span className="tier-legend-item"><span className="badge tier-partial">Partial</span> background context only</span>
        </div>
      )}

      <section className="card">
        <header className="card-header">
          <div>
            <h3 className="card-title">Retrieval</h3>
            <p className="muted small">{e.scoring_method}</p>
          </div>
          <span className="badge badge-yellow">RAG pattern</span>
        </header>
        <div className="card-body">
          <div className="kv-row"><span className="kv-key">Search terms</span>
            <span className="kv-value">
              {(e.search_terms || []).length
                ? <span className="chip-row">{e.search_terms.map((t) => <span key={t} className="chip chip-muted">{t}</span>)}</span>
                : '—'}
            </span>
          </div>
          <div className="kv-row"><span className="kv-key">Minimum score</span>
            <span className="kv-value">{e.min_score_threshold ?? '—'}</span>
          </div>
        </div>
      </section>

      {empty ? (
        <div className="card empty-state">
          <div className="empty-icon">∅</div>
          <h3 className="empty-title">Nothing relevant in the local knowledge base</h3>
          <p className="empty-text">
            {e.message || 'No documents passed the relevance threshold for this assessment. Nothing is shown rather than padding the list with loosely related material.'}
          </p>
          <button className="btn btn-ghost btn-sm" onClick={() => setActiveTab('assessment')}>Adjust symptoms</button>
        </div>
      ) : (
        <div className="doc-list">
          {docs.map((doc, i) => {
            const tier = doc.relevance_tier || 'partial';
            return (
              <article key={doc.title || i} className={`card doc-card doc-${tier}`}>
                <header className="card-header">
                  <div>
                    <h3 className="card-title">
                      {doc.title}
                      <span className={`badge tier-${tier}`} style={{ marginLeft: '0.5rem' }}>
                        {tier === 'strong' ? 'Strong match' : 'Partial match'}
                      </span>
                    </h3>
                    <p className="muted small">{doc.source} {doc.published ? `· ${doc.published}` : ''}</p>
                  </div>
                  <span className="doc-score" title="Retrieval score">
                    {(doc.relevance ?? Math.round((doc.retrieval_score || 0) * 100))}%
                  </span>
                </header>
                <div className="card-body">
                  <p className="doc-excerpt">{doc.excerpt}</p>

                  {(doc.supported_symptoms || []).length > 0 && (
                    <div className="doc-terms">
                      <span className="panel-label">Speaks to</span>
                      <div className="chip-row">
                        {doc.supported_symptoms.map((s) => (
                          <span key={s} className="chip chip-yellow">{String(s).replace(/_/g, ' ')}</span>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="doc-terms">
                    <span className="panel-label">Matched terms</span>
                    <div className="chip-row">
                      {(doc.matched_terms || []).map((t) => (
                        <span key={t} className="chip chip-muted">{t}</span>
                      ))}
                    </div>
                  </div>

                  <div className="kv-row"><span className="kv-key">Why it matched</span>
                    <span className="kv-value small">{doc.relevance_explanation}</span>
                  </div>
                  <div className="kv-row"><span className="kv-key">Retrieval score</span>
                    <span className="kv-value mono">{doc.retrieval_score}</span>
                  </div>
                  <div className="kv-row"><span className="kv-key">Connection</span>
                    <span className="kv-value small">{doc.connection_to_assessment}</span>
                  </div>

                  <details className="collapsible">
                    <summary>Limitations</summary>
                    <div className="collapsible-body">
                      <p className="small">{doc.limitations}</p>
                    </div>
                  </details>
                </div>
              </article>
            );
          })}
        </div>
      )}

      <p className="disclaimer">
        Documents come from a small bundled knowledge base. Retrieval is keyword overlap, not a
        literature search, and nothing here has been reviewed for your individual case.
      </p>
    </div>
  );
}
