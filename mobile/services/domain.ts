import type { Crop } from '../constants/crops';

// Ordered exactly as the v2 TorchScript export's class_names.json.
export const labels = [
  'Chilli___Healthy',
  'Chilli___White_Spot',
  'Citrus___Black_Spot',
  'Citrus___Canker',
  'Citrus___Greening',
  'Citrus___Healthy',
  'Out_of_Scope___Non_Leaf_or_Unsupported',
  'Potato___Early_Blight',
  'Potato___Healthy',
  'Potato___Late_Blight',
  'Tomato___Healthy',
  'Tomato___Leaf_Blight',
  'Tomato___Septoria_Leaf_Spot',
  'Wheat___Brown_Rust',
  'Wheat___Healthy',
  'Wheat___Yellow_Rust',
];
export const rejection = labels[6];
export const septoria = 'Tomato___Septoria_Leaf_Spot';
export const catalogue = labels.filter(
  (id) => id !== rejection && !id.endsWith('___Healthy'),
);
export const cropName = (id: string) => id.split('___')[0];
export const condition = (id: string) =>
  id.split('___')[1]?.replaceAll('_', ' ') || id;
export type Photo = {
  uri: string;
  mime: string;
  filename: string;
  width: number;
  height: number;
  file?: File;
  sampleCrop?: Crop['name'];
};
export type Profile = {
  symptoms: string[];
  prevention: string[];
  pathogen?: string;
};
// Short educational excerpt from the pilot profile, available offline.
export const septoriaOverview: Profile = {
  pathogen: 'Septoria lycopersici (fungus)',
  symptoms: [
    'Small round spots with pale centers and dark margins.',
    'Affected leaves may yellow.',
  ],
  prevention: ['Water the soil at the base of the plant.'],
};
export type Match = { id: string; confidence: number };
export type ScanOptions = { crop: Crop['name'] | null; focused: boolean };
export const defaultScanOptions: ScanOptions = { crop: null, focused: false };
type DecisionReason = 'out_of_scope' | 'low_confidence' | 'crop_mismatch' | 'views_disagree';
export type Prediction = Match & {
  kind: 'disease' | 'healthy' | 'uncertain' | 'unsupported';
  moderate: boolean;
  alternatives: Match[];
  profile: Profile;
  tips: string[];
  reason?: DecisionReason;
  guidance?: string;
  analyzedView?: 'full' | 'center';
};
export const percent = (fraction: number) =>
  (fraction * 100).toLocaleString(undefined, { maximumFractionDigits: 1 }) +
  '%';
export const messages = {
  invalid:
    'Choose a JPEG, PNG or WebP photo up to 10 MiB and 8192 pixels per side.',
  photo_content: 'Choose a clear leaf photo with visible markings or texture.',
  network: 'Connection lost. Check your network and try again.',
  server: 'The scan service is unavailable. Please try again.',
  timeout: 'The service took too long to reply. Please try again.',
  contract: 'The service returned information this app cannot read.',
  readiness:
    'The five-crop service is not ready. Please try again after the service is updated.',
  config: 'The service address or mode needs to be configured.',
  missing: 'A reviewed profile is not available for this condition.',
  cancelled: 'Request cancelled.',
};
export type Issue = keyof typeof messages;
export class ScanError extends Error {
  kind: Issue;
  constructor(kind: Issue) {
    super(messages[kind]);
    this.kind = kind;
  }
}
export const issueOf = (e: unknown): Issue =>
  e instanceof ScanError ? e.kind : 'server';
export function object(v: unknown): Record<string, unknown> {
  if (typeof v !== 'object' || v === null || Array.isArray(v))
    throw new ScanError('contract');
  return v as Record<string, unknown>;
}
function strings(v: unknown): string[] {
  if (v == null) return [];
  if (!Array.isArray(v) || !v.every((x) => typeof x === 'string'))
    throw new ScanError('contract');
  return v;
}
export function profileOf(v: unknown): Profile {
  const p = object(v);
  return {
    symptoms: strings(p.symptoms),
    prevention: strings(p.prevention),
    pathogen:
      typeof p.pathogen === 'string' && p.pathogen !== 'Unknown'
        ? p.pathogen
        : undefined,
  };
}
function match(id: unknown, confidence: unknown): Match {
  if (
    typeof id !== 'string' ||
    !labels.includes(id) ||
    typeof confidence !== 'number' ||
    !Number.isFinite(confidence) ||
    confidence < 0 ||
    confidence > 1
  )
    throw new ScanError('contract');
  return { id, confidence };
}
export function mapPrediction(input: unknown): Prediction {
  const p = object(input);
  if (
    p.success !== true ||
    !['HIGH', 'MODERATE', 'UNCERTAIN'].includes(String(p.triage_level))
  )
    throw new ScanError('contract');
  const top = match(p.predicted_class, p.confidence);
  const reason = p.decision_reason;
  if (reason != null && reason !== 'out_of_scope' && reason !== 'low_confidence' &&
      reason !== 'crop_mismatch' && reason !== 'views_disagree') {
    throw new ScanError('contract');
  }
  if (reason != null && p.triage_level !== 'UNCERTAIN') throw new ScanError('contract');
  if (p.analysis_view != null && p.analysis_view !== 'full' && p.analysis_view !== 'center') {
    throw new ScanError('contract');
  }
  const kind =
    reason === 'out_of_scope' || (reason == null && top.id === rejection)
      ? 'unsupported'
      : p.triage_level === 'UNCERTAIN'
        ? 'uncertain'
        : top.id.endsWith('___Healthy')
          ? 'healthy'
          : 'disease';
  if (!Array.isArray(p.top3_predictions)) throw new ScanError('contract');
  return {
    ...top,
    kind,
    moderate: p.triage_level === 'MODERATE',
    profile: profileOf(p.details),
    alternatives: p.top3_predictions
      .map((x) => {
        const a = object(x);
        return match(a.class_name, a.confidence);
      })
      .filter((a) => a.id !== top.id && a.id !== rejection),
    tips: strings(p.retake_guidelines),
    reason: reason ?? undefined,
    guidance: typeof p.action_guidance === 'string' ? p.action_guidance : undefined,
    analyzedView: p.analysis_view ?? undefined,
  };
}
export function imageFormat(size: number, bytes: Uint8Array) {
  if (size <= 0 || size > 10 * 1024 * 1024 || bytes.length < 12)
    throw new ScanError('invalid');
  const starts = (signature: number[], offset = 0) =>
    signature.every((b, i) => bytes[i + offset] === b);
  if (starts([255, 216, 255]))
    return { mime: 'image/jpeg', filename: 'leaf.jpg' };
  if (starts([137, 80, 78, 71, 13, 10, 26, 10]))
    return { mime: 'image/png', filename: 'leaf.png' };
  if (starts([82, 73, 70, 70]) && starts([87, 69, 66, 80], 8))
    return { mime: 'image/webp', filename: 'leaf.webp' };
  throw new ScanError('invalid');
}
