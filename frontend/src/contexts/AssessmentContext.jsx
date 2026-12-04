import {
  createContext, useContext, useState, useCallback, useEffect, useMemo, useRef,
} from 'react';
import {
  startConversation, sendConversationMessage, getConversation, resetConversation,
  createAssessment, previewAssessment,
} from '../services/api';

const AssessmentContext = createContext(null);

const SESSION_KEY = 'cdss_session_id';
const ASSESSMENT_KEY = 'cdss_current_assessment';
const RESULT_KEY = 'cdss_last_result';

function readStorage(key) {
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function writeStorage(key, value) {
  try {
    if (value === null || value === undefined) window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* storage unavailable — session simply won't persist */
  }
}

export function AssessmentProvider({ children }) {
  const [activeTab, setActiveTab] = useState('assessment');
  const [sessionId, setSessionId] = useState(() => readStorage(SESSION_KEY));
  const [convState, setConvState] = useState(null);
  const [messages, setMessages] = useState([]);
  const [suggestions, setSuggestions] = useState([]);
  const [conversationLoading, setConversationLoading] = useState(false);
  const [assessmentResult, setAssessmentResult] = useState(() => readStorage(RESULT_KEY));
  const [currentAssessment, setCurrentAssessment] = useState(() => readStorage(ASSESSMENT_KEY));
  const [liveAssessment, setLiveAssessment] = useState(null);
  const [viewedAssessment, setViewedAssessment] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  /* Bumped on every restart so widgets with local transcripts (floating
     assistant) can drop their old messages too. */
  const [conversationEpoch, setConversationEpoch] = useState(0);

  const startSession = useCallback(async () => {
    setError(null);
    const payload = await startConversation();
    writeStorage(SESSION_KEY, payload.session_id);
    setSessionId(payload.session_id);
    setConvState(payload.state);
    setMessages(payload.history || []);
    setSuggestions(payload.suggestions || []);
    return payload;
  }, []);

  /* Restore an existing session, or open a fresh one, on first mount. */
  const bootstrapped = useRef(false);
  useEffect(() => {
    if (bootstrapped.current) return undefined;
    bootstrapped.current = true;
    if (sessionId) {
      let cancelled = false;
      getConversation(sessionId)
        .then((payload) => {
          if (cancelled || !payload || payload.error) return;
          setConvState(payload.state);
          setMessages(payload.history || []);
          setSuggestions(payload.suggestions || []);
        })
        .catch(() => {
          if (cancelled) return;
          writeStorage(SESSION_KEY, null);
          setSessionId(null);
        });
      return () => { cancelled = true; };
    }
    startSession().catch(() => setError('Could not reach the assessment service.'));
    return undefined;
  }, [sessionId, startSession]);

  /* Keep the live preview (shared draft record) in step with the conversation.
     Debounced so rapid typing does not flood the pipeline. */
  useEffect(() => {
    if (!sessionId) return undefined;
    const hasSymptoms = (convState?.symptoms || []).length > 0;
    if (!hasSymptoms && !liveAssessment) return undefined;
    let cancelled = false;
    const timer = setTimeout(() => {
      previewAssessment({ session_id: sessionId })
        .then((result) => {
          if (!cancelled) setLiveAssessment(result);
        })
        .catch(() => { /* preview is best-effort; tabs keep the last known state */ });
    }, 450);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [sessionId, convState, liveAssessment]);

  const sendMessage = useCallback(async (text) => {
    if (!text || !text.trim()) return null;
    setConversationLoading(true);
    setError(null);
    try {
      let id = sessionId;
      if (!id) {
        const payload = await startConversation();
        id = payload.session_id;
        writeStorage(SESSION_KEY, id);
        setSessionId(id);
        setConvState(payload.state);
        setMessages(payload.history || []);
        setSuggestions(payload.suggestions || []);
      }
      const payload = await sendConversationMessage(id, text.trim());
      setConvState(payload.state);
      setMessages(payload.history || []);
      setSuggestions(payload.suggestions || []);
      return payload;
    } catch (err) {
      setError(err.message);
      return null;
    } finally {
      setConversationLoading(false);
    }
  }, [sessionId]);

  const restartConversation = useCallback(async () => {
    setError(null);
    setViewedAssessment(null);
    setLiveAssessment(null);
    /* Drop the old transcript immediately so the chat is empty even if the
       network call is slow or fails. */
    setMessages([]);
    setSuggestions([]);
    setConvState(null);
    setConversationEpoch((n) => n + 1);
    if (!sessionId) return startSession();
    try {
      const payload = await resetConversation(sessionId);
      setConvState(payload.state);
      setMessages(payload.history || []);
      setSuggestions(payload.suggestions || []);
      return payload;
    } catch (err) {
      /* Session is gone server-side — open a brand-new one. */
      writeStorage(SESSION_KEY, null);
      setSessionId(null);
      return startSession();
    }
  }, [sessionId, startSession]);

  const runAssessment = useCallback(async (extra = {}) => {
    if (!sessionId) throw new Error('Start a conversation before running an assessment.');
    setLoading(true);
    setError(null);
    try {
      const result = await createAssessment({ session_id: sessionId, ...extra });
      setAssessmentResult(result);
      writeStorage(RESULT_KEY, result);
      setCurrentAssessment(result);
      writeStorage(ASSESSMENT_KEY, result);
      setViewedAssessment(null);
      return result;
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  const loadAssessment = useCallback((assessment) => {
    setCurrentAssessment(assessment);
    writeStorage(ASSESSMENT_KEY, assessment);
    setAssessmentResult((prev) => (assessment && assessment.assessment_id === prev?.assessment_id
      ? prev : assessment));
  }, []);

  /* Open a past record for reading WITHOUT touching the live conversation
     or the assessment the clinician is currently working on. */
  const viewRecord = useCallback((assessment) => {
    setViewedAssessment(assessment || null);
  }, []);

  const closeViewedRecord = useCallback(() => {
    setViewedAssessment(null);
  }, []);

  const clearAssessment = useCallback(() => {
    setCurrentAssessment(null);
    setAssessmentResult(null);
    setViewedAssessment(null);
    writeStorage(ASSESSMENT_KEY, null);
    writeStorage(RESULT_KEY, null);
  }, []);

  /* One record for the whole app: saved assessment wins, then a history record
     the clinician opened, then the live conversation preview. */
  const effectiveAssessment = useMemo(
    () => viewedAssessment || currentAssessment || liveAssessment,
    [viewedAssessment, currentAssessment, liveAssessment],
  );

  const isViewingHistory = Boolean(viewedAssessment);
  const isLiveDraft = !viewedAssessment && !currentAssessment && Boolean(liveAssessment);

  const value = useMemo(() => ({
    activeTab,
    setActiveTab,
    sessionId,
    convState,
    messages,
    suggestions,
    conversationLoading,
    conversationEpoch,
    sendMessage,
    startSession,
    restartConversation,
    currentAssessment,
    assessmentResult,
    liveAssessment,
    viewedAssessment,
    effectiveAssessment,
    isViewingHistory,
    isLiveDraft,
    viewRecord,
    closeViewedRecord,
    setAssessment: loadAssessment,
    runAssessment,
    clearAssessment,
    loading,
    setLoading,
    error,
    setError,
  }), [
    activeTab, sessionId, convState, messages, suggestions, conversationLoading,
    conversationEpoch, sendMessage, startSession, restartConversation,
    currentAssessment, assessmentResult,
    liveAssessment, viewedAssessment, effectiveAssessment, isViewingHistory, isLiveDraft,
    viewRecord, closeViewedRecord, loadAssessment, runAssessment, clearAssessment,
    loading, error,
  ]);

  return (
    <AssessmentContext.Provider value={value}>
      {children}
    </AssessmentContext.Provider>
  );
}

export function useAssessment() {
  const ctx = useContext(AssessmentContext);
  if (!ctx) throw new Error('useAssessment must be used within AssessmentProvider');
  return ctx;
}
