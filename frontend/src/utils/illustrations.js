/**
 * Stable symptom → medical illustration mapping.
 *
 * Priority order (never keyed by free display text):
 *   1. Backend `symptom_details` (stable ID + image_file, already resolved
 *      against the downloaded library when a mapping exists).
 *   2. Local manifest fetched from /static/images/manifest.json (same central
 *      mapping the backend uses) — keyed by stable ID.
 *   3. Regional SVGs under frontend/public/illustrations/ — neutral fallback.
 *
 * Educational illustrations only. Never used to determine a clinical prediction.
 */

const REGION_FILES = {
  head: 'head.svg',
  chest: 'chest.svg',
  abdomen: 'abdomen.svg',
  back: 'back.svg',
  limbs: 'limbs.svg',
  skin: 'skin.svg',
  eye: 'eye.svg',
  throat: 'throat.svg',
  urinary: 'urinary.svg',
  general: 'general.svg',
};

const SYMPTOM_MAP = {
  headache: { region: 'head', label: 'Headache' },
  dizziness: { region: 'head', label: 'Dizziness' },
  confusion: { region: 'head', label: 'Confusion' },
  ear_pain: { region: 'head', label: 'Ear pain' },
  runny_nose: { region: 'head', label: 'Runny nose' },
  sneezing: { region: 'head', label: 'Sneezing' },
  neck_stiffness: { region: 'back', label: 'Neck stiffness' },
  eye_pain: { region: 'eye', label: 'Eye pain' },
  sore_eye: { region: 'eye', label: 'Sore eye' },
  sore_throat: { region: 'throat', label: 'Sore throat' },
  cough: { region: 'chest', label: 'Cough' },
  breathing_difficulty: { region: 'chest', label: 'Breathing difficulty' },
  wheezing: { region: 'chest', label: 'Wheezing' },
  chest_pain: { region: 'chest', label: 'Chest pain' },
  palpitations: { region: 'chest', label: 'Palpitations' },
  abdominal_pain: { region: 'abdomen', label: 'Abdominal pain' },
  nausea: { region: 'abdomen', label: 'Nausea' },
  vomiting: { region: 'abdomen', label: 'Vomiting' },
  diarrhea: { region: 'abdomen', label: 'Diarrhea' },
  back_pain: { region: 'back', label: 'Back pain' },
  joint_pain: { region: 'limbs', label: 'Joint pain' },
  muscle_pain: { region: 'limbs', label: 'Muscle pain' },
  urinary_pain: { region: 'urinary', label: 'Painful urination' },
  frequent_urination: { region: 'urinary', label: 'Frequent urination' },
  rash: { region: 'skin', label: 'Skin rash' },
  itching: { region: 'skin', label: 'Itching' },
  fever: { region: 'general', label: 'Fever' },
  chills: { region: 'general', label: 'Chills' },
  sweats: { region: 'general', label: 'Heavy sweats' },
  night_sweats: { region: 'general', label: 'Night sweats' },
  fatigue: { region: 'general', label: 'Fatigue' },
  loss_of_appetite: { region: 'general', label: 'Loss of appetite' },
};

/* ---- Central manifest (fetched once from the backend static library) ---- */
let manifestPromise = null;
let manifest = null;

function normalizeKey(key) {
  return String(key || '').trim().toLowerCase().replace(/[\s\-]+/g, '_');
}

export function loadManifest() {
  if (!manifestPromise) {
    manifestPromise = fetch('/static/images/manifest.json')
      .then((r) => (r.ok ? r.json() : null))
      .then((m) => { manifest = m; return m; })
      .catch(() => { manifest = null; return null; });
  }
  return manifestPromise;
}

// Kick off the fetch immediately so the manifest is usually ready before first paint.
loadManifest();

/**
 * Build a src URL from a backend/local filename or absolute path.
 * - Absolute paths (starting with `/`) are used as-is (library URLs).
 * - Bare filenames that exist in the manifest map to /static/images/.
 * - Anything else falls back to the regional SVG under /illustrations/.
 */
export function illustrationUrl(file) {
  if (!file) return null;
  if (file.startsWith('/')) return file;
  if (manifest && manifest.images && manifest.images[file]) {
    return `/static/images/${file}`;
  }
  return `/illustrations/${file}`;
}

function libraryImageForId(id) {
  if (!manifest || !manifest.mappings) return null;
  const filename = manifest.mappings[id];
  if (!filename) return null;
  return illustrationUrl(filename);
}

/**
 * Resolve a symptom (stable ID string or backend detail object) to
 * { id, label, region, query, src }. Never guesses across body regions —
 * a stomach symptom can never render a chest image.
 */
export function resolveSymptom(symptom) {
  // Backend detail objects carry id/label/image_file directly.
  if (symptom && typeof symptom === 'object' && symptom.id) {
    const file = symptom.image_file
      || libraryImageForId(symptom.id)
      || (symptom.body_region && REGION_FILES[symptom.body_region])
      || null;
    return {
      id: symptom.id,
      label: symptom.label || String(symptom.id).replace(/_/g, ' '),
      region: symptom.body_region || 'general',
      query: symptom.illustration_query || `medical illustration ${symptom.id}`,
      src: illustrationUrl(file || REGION_FILES.general),
    };
  }
  const id = typeof symptom === 'string' ? symptom : String(symptom?.id || '');
  const entry = SYMPTOM_MAP[id];
  const librarySrc = libraryImageForId(id);
  if (entry || librarySrc) {
    return {
      id,
      label: entry?.label || id.replace(/_/g, ' '),
      region: entry?.region || 'general',
      query: `medical illustration ${(entry?.label || id).toLowerCase()}`,
      src: librarySrc || illustrationUrl(REGION_FILES[entry?.region || 'general']),
    };
  }
  // Unknown ID: fall back to the general figure — never to another symptom's image.
  return {
    id,
    label: id.replace(/_/g, ' '),
    region: 'general',
    query: `medical illustration ${id.replace(/_/g, ' ')}`,
    src: illustrationUrl(REGION_FILES.general),
  };
}

export function resolveSymptoms(symptoms = [], details = []) {
  // Prefer backend-provided details (stable IDs) when available.
  if (Array.isArray(details) && details.length) {
    return details.map(resolveSymptom);
  }
  return symptoms.map(resolveSymptom);
}

/**
 * Free-text search helper: resolves queries like "heart", "back pain",
 * "stomach pain" against the central manifest (mappings + search aliases).
 * Returns { src, label, id } or null when nothing matches (caller shows a
 * neutral fallback and the missing mapping is already logged server-side).
 */
export function searchImage(query) {
  if (!manifest || !query) return null;
  const norm = normalizeKey(query);
  if (!norm) return null;
  const mappings = manifest.mappings || {};
  const aliases = manifest.search_aliases || {};

  let mappingKey = mappings[norm] ? norm : null;
  if (!mappingKey && aliases[norm]) {
    const target = normalizeKey(aliases[norm]);
    if (mappings[target]) mappingKey = target;
  }
  if (!mappingKey) return null;

  const filename = mappings[mappingKey];
  return {
    id: mappingKey,
    label: mappingKey.replace(/_/g, ' '),
    src: illustrationUrl(filename),
  };
}
