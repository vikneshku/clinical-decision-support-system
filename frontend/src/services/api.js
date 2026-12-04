const API_BASE = import.meta.env.VITE_API_URL || 'https://clinical-decision-support-system-revi.onrender.com/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const message = data.error || `${options.method || 'GET'} ${path} failed (${res.status})`;
    throw new Error(message);
  }
  return data;
}

/* ---------------- conversation (stateful intake assistant) ---------------- */

export async function startConversation(sessionId = null) {
  return request('/conversation/start', {
    method: 'POST',
    body: JSON.stringify(sessionId ? { session_id: sessionId } : {}),
  });
}

export async function sendConversationMessage(sessionId, message) {
  return request('/conversation/message', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId, message }),
  });
}

export async function getConversation(sessionId) {
  return request(`/conversation/${sessionId}`);
}

export async function resetConversation(sessionId) {
  return request(`/conversation/${sessionId}`, { method: 'DELETE' });
}

export async function getDatasetStats() {
  return request('/conversation/dataset/stats');
}

/* ---------------- assessments ---------------- */

export async function createAssessment(data) {
  return request('/assessment', { method: 'POST', body: JSON.stringify(data) });
}

/* Run the full pipeline without saving — used to keep every tab in sync with
   the live conversation. Returns { preview: true } shaped like a saved result. */
export async function previewAssessment(data) {
  return request('/assessment/preview', { method: 'POST', body: JSON.stringify(data) });
}

export async function getAssessment(assessmentId) {
  const res = await fetch(`${API_BASE}/assessment/${assessmentId}`);
  if (!res.ok) throw new Error('Assessment not found');
  return res.json();
}

export async function extractSymptoms(text, context = {}) {
  const res = await fetch(`${API_BASE}/symptoms/extract`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, context }),
  });
  if (!res.ok) throw new Error('Extraction failed');
  return res.json();
}

export async function analyzeConversation(messages, context = {}) {
  const res = await fetch(`${API_BASE}/symptoms/analyze`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ messages, context }),
  });
  if (!res.ok) throw new Error('Analysis failed');
  return res.json();
}

export async function predictDisease(symptoms, context, strategy = null) {
  const body = { symptoms, context };
  if (strategy) body.strategy = strategy;
  const res = await fetch(`${API_BASE}/prediction`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error('Prediction failed');
  return res.json();
}

export async function getStrategies() {
  const res = await fetch(`${API_BASE}/prediction/strategies`);
  return res.json();
}

export async function retrieveEvidence(query, symptoms) {
  const res = await fetch(`${API_BASE}/evidence/retrieve`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, symptoms }),
  });
  if (!res.ok) throw new Error('Evidence retrieval failed');
  return res.json();
}

export async function getAssessmentEvidence(assessmentId) {
  const res = await fetch(`${API_BASE}/evidence/${assessmentId}`);
  if (!res.ok) throw new Error('Evidence not found');
  return res.json();
}

export async function generateRecommendation(data) {
  const res = await fetch(`${API_BASE}/recommendation`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error('Recommendation generation failed');
  return res.json();
}

export async function getAlerts(limit = 50) {
  const res = await fetch(`${API_BASE}/alerts?limit=${limit}`);
  return res.json();
}

export async function getAssessmentAlerts(assessmentId) {
  const res = await fetch(`${API_BASE}/alerts/${assessmentId}`);
  return res.json();
}

export async function getHistory(limit = 50) {
  const res = await fetch(`${API_BASE}/history?limit=${limit}`);
  return res.json();
}

export async function getAssessmentDetail(assessmentId) {
  const res = await fetch(`${API_BASE}/history/${assessmentId}`);
  if (!res.ok) throw new Error('Assessment not found');
  return res.json();
}
