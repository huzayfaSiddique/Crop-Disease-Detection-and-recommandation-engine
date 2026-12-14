import { apiClient } from './api';
import { apiUrl, mode, scenario } from './config';
import { catalogue, ScanError, type Photo } from './domain';
import { delay, mockPrediction, sampleProfile, septoria } from './mock';
const api = apiClient(apiUrl);
function live() {
  if (mode !== 'mock' && mode !== 'live') throw new ScanError('config');
  return mode === 'live';
}
export async function predict(
  photo: Photo,
  retry: boolean,
  signal: AbortSignal,
) {
  if (live()) return api.predict(photo, signal);
  await delay(950, signal);
  return mockPrediction(scenario(), retry);
}
export async function diseaseList(signal: AbortSignal) {
  if (live()) return api.diseases(signal);
  await delay(180, signal);
  if (scenario() === 'library-error') throw new ScanError('server');
  return scenario() === 'library-empty' ? [] : catalogue;
}
export async function diseaseDetail(id: string, signal: AbortSignal) {
  if (live()) return api.disease(id, signal);
  await delay(120, signal);
  if (id !== septoria) throw new ScanError('missing');
  return sampleProfile;
}
