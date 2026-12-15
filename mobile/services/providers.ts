import { apiClient } from './api';
import { apiUrl, mode, scenario } from './config';
import { cropName, ScanError, septoria, septoriaOverview, type Photo, type Prediction, type ScanOptions } from './domain';
import { delay, mockPrediction } from './mock';
const api = apiClient(apiUrl);
function live() {
  if (mode !== 'mock' && mode !== 'live') throw new ScanError('config');
  return mode === 'live';
}
export async function checkConnection(signal: AbortSignal) {
  if (live()) await api.health(signal);
}
export async function predict(
  photo: Photo,
  retry: boolean,
  signal: AbortSignal,
  options: ScanOptions,
) {
  if (live()) return api.predict(photo, signal, options);
  await delay(950, signal);
  const prediction: Prediction = {
    ...mockPrediction(scenario(), retry),
    analyzedView: options.focused ? 'center' : 'full',
  };
  if (options.crop && (prediction.kind === 'disease' || prediction.kind === 'healthy') &&
      cropName(prediction.id) !== options.crop) {
    return { ...prediction, kind: 'uncertain' as const, reason: 'crop_mismatch' as const,
      guidance: 'The model matched a different crop. Check your selection or take a clearer photo.' };
  }
  return prediction;
}
export async function diseaseDetail(id: string, signal: AbortSignal) {
  if (live()) return api.disease(id, signal);
  await delay(120, signal);
  if (id !== septoria) throw new ScanError('missing');
  return septoriaOverview;
}
