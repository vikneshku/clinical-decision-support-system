import { useState, useRef, useEffect } from 'react';
import { useAssessment } from '../contexts/AssessmentContext';

const TAB_HINTS = {
  assessment: 'Describe your symptoms here; the assistant asks only for what it still needs, then you run the assessment.',
  dashboard: 'Risk level, top condition, symptoms and the recommended next step for the current assessment.',
  prediction: 'The ranked conditions, the model that was selected, and an honest note when the data is too thin to rank anything.',
  evidence: 'Documents retrieved from the local knowledge base, with matched terms and retrieval scores.',
  recommendations: 'The suggested next step plus the safety checks that approved or blocked it.',
  alerts: 'Risk state transitions and which observers were notified.',
  history: 'Previously saved assessments; select one to load it back.',
  clinician: 'Raw pipeline outputs, strategy registry and the conversation state object.',
};

const META_PATTERNS = [
  /what (?:can|should) i do (?:here|next)/i,
  /what is (?:this|the) (?:tab|page|screen)/i,
  /how (?:do|does) (?:i|this) work/i,
  /explain (?:this|the) (?:tab|page)/i,
  /what does (?:this|the) (?:tab|page) show/i,
  /help/i,
  /what do i do/i,
  /what am i looking at/i,
];

function isMetaQuestion(text) {
  return META_PATTERNS.some((re) => re.test(text));
}

function localAnswer(tab, text, currentAssessment, convState) {
  const lower = text.toLowerCase();

  if (/risk/.test(lower) && currentAssessment) {
    return `Current risk level: ${currentAssessment.risk_level} (score ${Math.round(currentAssessment.risk_score ?? 0)}). `
      + 'This is a heuristic index from the rule-based prototype, not a measured clinical value.';
  }
  if (/(missing|still need|what.*need|incomplete)/.test(lower)) {
    const missing = convState?.missing_information || [];
    return missing.length
      ? `Still needed: ${missing.join('; ')}. Answer those in the assessment chat and every tab updates live.`
      : 'Nothing further is required — you can run the assessment whenever you are ready.';
  }
  if (/(symptom|what.*found|what.*extract)/.test(lower)) {
    const symptoms = convState?.symptoms || [];
    const labels = symptoms.map((s) => (typeof s === 'string' ? s.replace(/_/g, ' ') : s.label));
    return labels.length
      ? `So far I have: ${labels.join(', ')}. `
        + (convState.missing_information?.length
          ? `Still needed: ${convState.missing_information.join('; ')}.`
          : 'Nothing further is required before running the assessment.')
      : 'No symptoms recorded yet. Tell me what you are feeling and I will ask only what I still need';
  }
  if (/(condition|prediction)/.test(lower) && currentAssessment) {
    const top = currentAssessment.prediction?.possible_conditions?.[0];
    return top
      ? `Top ranked condition: ${top.condition} at ${top.score}% relative score. `
        + currentAssessment.prediction?.score_basis
      : 'No ranking is available — the model reported insufficient data rather than inventing one.';
  }

  return `${TAB_HINTS[tab]} ${currentAssessment ? '' : 'Run an assessment first to populate this tab.'}`.trim();
}

export default function FloatingAssistant() {
  const {
    activeTab, sendMessage, conversationLoading, effectiveAssessment, convState,
    setActiveTab, runAssessment, loading, conversationEpoch, restartConversation,
  } = useAssessment();
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const listRef = useRef(null);
  const lastEpoch = useRef(conversationEpoch);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: 'smooth' });
  }, [messages, open]);

  const greeting = () => `Clinical assistant — currently on the ${activeTab} tab. ${TAB_HINTS[activeTab]}`;

  /* Drop the local transcript whenever the shared conversation is restarted. */
  useEffect(() => {
    if (lastEpoch.current !== conversationEpoch) {
      lastEpoch.current = conversationEpoch;
      setMessages(open ? [{ role: 'assistant', content: greeting() }] : []);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [conversationEpoch]);

  const handleOpen = () => {
    if (!open) setMessages([{ role: 'assistant', content: greeting() }]);
    setOpen(!open);
  };

  const handleSend = async () => {
    const text = input.trim();
    if (!text) return;
    setInput('');
    setMessages((prev) => [...prev, { role: 'patient', content: text }]);

    if (isMetaQuestion(text)) {
      setMessages((prev) => [...prev, {
        role: 'assistant',
        content: localAnswer(activeTab, text, effectiveAssessment, convState),
      }]);
      return;
    }

    setMessages((prev) => [...prev, { role: 'assistant', content: '…' }]);
    const payload = await sendMessage(text);
    setMessages((prev) => {
      const rest = prev.slice(0, -1);
      if (!payload) return [...rest, { role: 'assistant', content: 'I could not reach the assessment service. Please try again.' }];
      return [...rest, { role: 'assistant', content: payload.reply }];
    });
    if (payload?.urgent) setMessages((prev) => [...prev, {
      role: 'assistant',
      content: 'This is flagged as a possible emergency — please contact emergency services now.',
    }]);
  };

  const quickAction = async (label, fn) => {
    setMessages((prev) => [...prev, { role: 'patient', content: label }]);
    const result = await fn();
    if (typeof result === 'string') {
      setMessages((prev) => [...prev, { role: 'assistant', content: result }]);
    }
  };

  const missing = convState?.missing_information || [];
  const ready = Boolean(convState?.symptoms?.length) && missing.length === 0;

  return (
    <>
      {open && (
        <div className="assistant-panel card" role="dialog" aria-label="Clinical assistant">
          <header className="card-header assistant-header">
            <div>
              <h3 className="card-title">Clinical assistant</h3>
              <p className="muted small">Context: {activeTab} · writes into the shared assessment record</p>
            </div>
            <button className="icon-btn" onClick={() => setOpen(false)} aria-label="Close assistant">✕</button>
          </header>

          <div className="assistant-messages" ref={listRef}>
            {messages.map((m, i) => (
              <div key={i} className={`assistant-msg ${m.role}`}>
                <span className="assistant-avatar">{m.role === 'assistant' ? '⚕' : 'You'}</span>
                <span className="assistant-text">{m.content}</span>
              </div>
            ))}
            {conversationLoading && (
              <div className="assistant-msg assistant">
                <span className="assistant-avatar">⚕</span>
                <span className="assistant-text typing"><span /><span /><span /></span>
              </div>
            )}
          </div>

          <div className="assistant-quick">
            <button
              className="chip chip-suggestion"
              onClick={() => quickAction('What is still missing?', () => localAnswer(
                activeTab, 'what is missing', effectiveAssessment, convState,
              ))}
            >
              What's missing?
            </button>
            {ready && (
              <button
                className="chip chip-suggestion"
                disabled={loading}
                onClick={() => quickAction('Run the assessment', async () => {
                  try {
                    await runAssessment();
                    setActiveTab('dashboard');
                    return 'Assessment run. The Dashboard now shows risk, prediction, evidence and next steps.';
                  } catch (err) {
                    return `I could not run the assessment: ${err.message}`;
                  }
                })}
              >
                Run assessment
              </button>
            )}
            <button className="chip chip-suggestion" onClick={() => setActiveTab('assessment')}>
              Open assessment
            </button>
            <button
              className="chip chip-suggestion"
              onClick={() => quickAction('New conversation', async () => {
                await restartConversation();
                return 'Started a fresh conversation. The old messages have been cleared.';
              })}
            >
              New conversation
            </button>
          </div>

          <div className="assistant-input">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') handleSend(); }}
              placeholder="Ask about this page or describe a symptom…"
              disabled={conversationLoading}
            />
            <button className="btn btn-primary btn-sm" onClick={handleSend} disabled={conversationLoading || !input.trim()}>
              Send
            </button>
          </div>
        </div>
      )}

      <button className="assistant-fab" onClick={handleOpen} aria-label="Open clinical assistant">
        {open ? '✕' : '⚕'}
      </button>
    </>
  );
}
