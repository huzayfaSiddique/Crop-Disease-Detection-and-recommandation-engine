import {
  labels,
  rejection,
  ScanError,
  type Issue,
  type Prediction,
  type Profile,
} from './domain.ts';
export const septoria = labels[12];
// Educational excerpt from the repository's older tomato profile. Review pending.
export const sampleProfile: Profile = {
  pathogen: 'Septoria lycopersici (fungus)',
  symptoms: [
    'Small round spots with pale centers and dark margins.',
    'Affected leaves may yellow.',
  ],
  prevention: ['Water the soil at the base of the plant.'],
};
export async function delay(ms: number, signal: AbortSignal) {
  if (signal.aborted) throw new ScanError('cancelled');
  await new Promise<void>((resolve, reject) => {
    const abort = () => {
      clearTimeout(timer);
      reject(new ScanError('cancelled'));
    };
    const timer = setTimeout(() => {
      signal.removeEventListener('abort', abort);
      resolve();
    }, ms);
    signal.addEventListener('abort', abort, { once: true });
  });
}
const examples: Record<string, string> = {
  chilli: labels[1],
  citrus: labels[3],
  potato: labels[7],
  tomato: septoria,
  wheat: labels[15],
  healthy: labels[10],
  moderate: septoria,
  'low-confidence': septoria,
  unsupported: rejection,
  'missing-profile': labels[2],
};
export function mockPrediction(name: string, retry: boolean): Prediction {
  if (name === 'invalid') throw new ScanError('invalid');
  if (['network', 'server', 'timeout'].includes(name) && !retry)
    throw new ScanError(name as Issue);
  const id = examples[name] ?? septoria;
  return {
    id,
    kind:
      id === rejection
        ? 'unsupported'
        : name === 'low-confidence'
          ? 'uncertain'
          : name === 'healthy'
            ? 'healthy'
            : 'disease',
    moderate: name === 'moderate',
    confidence:
      name === 'low-confidence' ? 0.52 : name === 'moderate' ? 0.82 : 0.92,
    alternatives: [
      { id: id === labels[11] ? septoria : labels[11], confidence: 0.05 },
      { id: labels[14], confidence: 0.02 },
    ],
    profile: id === septoria ? sampleProfile : { symptoms: [], prevention: [] },
    tips: [],
  };
}
