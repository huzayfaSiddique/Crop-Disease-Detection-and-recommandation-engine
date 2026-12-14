export const mode = process.env.EXPO_PUBLIC_PREDICTION_MODE || 'mock';
export const apiUrl = (process.env.EXPO_PUBLIC_API_URL || '').replace(
  /\/+$/,
  '',
);
export function scenario() {
  // Optional override for local development browser QA. Release builds omit this branch.
  if (__DEV__ && typeof window !== 'undefined' && window.sessionStorage) {
    const testCase = window.sessionStorage.getItem('croptriage-scenario');
    if (testCase) return testCase;
  }
  return process.env.EXPO_PUBLIC_MOCK_SCENARIO || 'tomato';
}
