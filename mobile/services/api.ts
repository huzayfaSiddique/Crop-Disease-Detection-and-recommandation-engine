import {
  catalogue,
  labels,
  mapPrediction,
  object,
  profileOf,
  ScanError,
  type Photo,
} from './domain.ts';

export function apiClient(base: string, timeoutMs = 20000) {
  async function request(
    path: string,
    signal: AbortSignal,
    body?: FormData,
  ): Promise<unknown> {
    if (!/^https?:\/\//i.test(base)) throw new ScanError('config');
    const controller = new AbortController();
    const cancel = () => controller.abort();
    if (signal.aborted) throw new ScanError('cancelled');
    signal.addEventListener('abort', cancel);
    const timer = setTimeout(cancel, timeoutMs);
    try {
      const res = await fetch(base + path, {
        method: body ? 'POST' : 'GET',
        body,
        signal: controller.signal,
      });
      if (!res.ok) {
        if (res.status === 404 && path.startsWith('/api/diseases/'))
          throw new ScanError('missing');
        throw new ScanError(
          [400, 413, 415, 422].includes(res.status) ? 'invalid' : 'server',
        );
      }
      return await res.json();
    } catch (e) {
      if (signal.aborted) throw new ScanError('cancelled');
      if (controller.signal.aborted) throw new ScanError('timeout');
      if (e instanceof ScanError) throw e;
      throw new ScanError(e instanceof SyntaxError ? 'contract' : 'network');
    } finally {
      clearTimeout(timer);
      signal.removeEventListener('abort', cancel);
    }
  }
  async function health(signal: AbortSignal) {
    const h = object(await request('/api/health', signal));
    const classes = h.supported_classes;
    if (
      h.status !== 'ONLINE' ||
      h.model_loaded !== true ||
      h.num_classes !== labels.length ||
      !Array.isArray(classes) ||
      classes.length !== labels.length ||
      !labels.every((v, i) => classes[i] === v)
    )
      throw new ScanError('readiness');
    return { classes: labels };
  }
  return {
    health,
    async predict(photo: Photo, signal: AbortSignal) {
      await health(signal);
      const data = new FormData();
      if (photo.file) data.append('file', photo.file, photo.filename);
      else
        data.append('file', {
          uri: photo.uri,
          name: photo.filename,
          type: photo.mime,
        } as unknown as Blob);
      return mapPrediction(await request('/api/predict', signal, data));
    },
    async diseases(signal: AbortSignal) {
      await health(signal);
      const result = await request('/api/diseases', signal);
      if (!Array.isArray(result)) throw new ScanError('contract');
      return result
        .map((item) => object(item).class_name)
        .filter(
          (v): v is string => typeof v === 'string' && catalogue.includes(v),
        );
    },
    async disease(id: string, signal: AbortSignal) {
      if (!catalogue.includes(id)) throw new ScanError('missing');
      await health(signal);
      return profileOf(
        await request('/api/diseases/' + encodeURIComponent(id), signal),
      );
    },
  };
}
