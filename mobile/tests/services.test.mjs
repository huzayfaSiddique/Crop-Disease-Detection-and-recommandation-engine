import test from 'node:test';
import assert from 'node:assert/strict';
import {
  labels,
  rejection,
  catalogue,
  percent,
  imageFormat,
  mapPrediction,
} from '../services/domain.ts';
import { mockPrediction, delay } from '../services/mock.ts';
import { requestSlot } from '../services/request-slot.ts';
import { apiClient } from '../services/api.ts';
import { fieldGuide, guideClasses } from '../constants/fieldGuides.ts';

const fixture = {
  success: true,
  predicted_class: labels[12],
  confidence: 0.92,
  triage_level: 'HIGH',
  top3_predictions: [],
  details: {},
};
const err = (kind) => (e) => e.kind === kind;
const fresh = () => new AbortController().signal;

test('each supported disease and healthy class has an inspection guide', () => {
  assert.deepEqual(guideClasses, labels.filter((id) => id !== rejection));
  for (const id of guideClasses) {
    const guide = fieldGuide(id);
    for (const section of ['cue', 'signs', 'inspect', 'lookAlikes']) {
      assert.ok(guide?.[section]?.trim(), id + ' is missing ' + section);
    }
  }
  assert.equal(fieldGuide(rejection), undefined);
  assert.equal(fieldGuide('toString'), undefined);
});
test('rejection is never shown as a possible disease alternative', () => {
  const r = mapPrediction({
    ...fixture,
    top3_predictions: [
      { class_name: rejection, confidence: 0.05 },
      { class_name: labels[11], confidence: 0.03 },
    ],
  });
  assert.deepEqual(r.alternatives, [{ id: labels[11], confidence: 0.03 }]);
});

test('a flat-image upload response asks for a different photo', async (t) => {
  t.mock.method(globalThis, 'fetch', async (url) => url.endsWith('/health')
    ? Response.json({ status: 'ONLINE', model_loaded: true, num_classes: 16, supported_classes: labels })
    : Response.json({ detail: { code: 'flat_image' } }, { status: 422 }));
  const photo = { file: new File(['image'], 'leaf.png', { type: 'image/png' }), filename: 'leaf.png' };
  await assert.rejects(apiClient('http://fixture').predict(photo, fresh()), err('photo_content'));
});
test('preserve server decisions, accept absent optional information and format confidence once', () => {
  const r = mapPrediction(fixture);
  assert.equal(percent(r.confidence), '92%');
  assert.deepEqual(r.tips, []);
  assert.equal(r.kind, 'disease');
  assert.equal(
    mapPrediction({ ...fixture, predicted_class: labels[10] }).kind,
    'healthy',
  );
  assert.ok(mapPrediction({ ...fixture, triage_level: 'MODERATE' }).moderate);
  assert.equal(
    mapPrediction({ ...fixture, triage_level: 'UNCERTAIN' }).kind,
    'uncertain',
  );
  assert.equal(
    mapPrediction({ ...fixture, predicted_class: rejection }).kind,
    'unsupported',
  );
  for (const confidence of [92, -1, NaN, null])
    assert.throws(
      () => mapPrediction({ ...fixture, confidence }),
      err('contract'),
    );
  assert.throws(
    () => mapPrediction({ ...fixture, success: false }),
    err('contract'),
  );
});
test('catalogue exposes ten disease labels across five crops only', () => {
  assert.equal(catalogue.length, 10);
  assert.equal(new Set(catalogue.map((x) => x.split('___')[0])).size, 5);
  assert.ok(catalogue.every((x) => !x.includes('Healthy') && x !== rejection));
});
test('validate actual file signature and exact 10 MiB limit', () => {
  const head = Uint8Array.from([255, 216, 255, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
  assert.equal(imageFormat(10485760, head).mime, 'image/jpeg');
  for (const size of [0, 10485761])
    assert.throws(() => imageFormat(size, head), err('invalid'));
  assert.throws(() => imageFormat(12, new Uint8Array(12)), err('invalid'));
});
test('fixtures cover all crops, empty education, repeatable fault and recovery', () => {
  for (const c of ['chilli', 'citrus', 'potato', 'tomato', 'wheat'])
    assert.ok(mockPrediction(c, false).id.toLowerCase().startsWith(c));
  for (const e of ['network', 'server', 'timeout']) {
    assert.throws(() => mockPrediction(e, false), err(e));
    assert.equal(mockPrediction(e, true).kind, 'disease');
  }
  assert.throws(() => mockPrediction('invalid', false), err('invalid'));
  assert.deepEqual(
    mockPrediction('missing-profile', false).profile.symptoms,
    [],
  );
});
test('duplicate submission, cancellation and late response cannot replace a newer result', async () => {
  const slot = requestSlot(),
    old = slot.begin();
  assert.equal(slot.begin(), null);
  const pending = delay(1000, old.signal);
  slot.cancel();
  const next = slot.begin();
  await assert.rejects(pending, err('cancelled'));
  assert.equal(slot.finish(old), false);
  assert.equal(slot.finish(next), true);
});
test('HTTP contract uses ordered health gate, multipart file, GETs and typed details', async (t) => {
  const calls = [];
  const photo = {
    file: new File(['leaf'], 'leaf.jpg', { type: 'image/jpeg' }),
    filename: 'leaf.jpg',
  };
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push(url);
    if (url.endsWith('/health'))
      return Response.json({
        status: 'ONLINE',
        model_loaded: true,
        num_classes: 16,
        supported_classes: labels,
      });
    if (url.endsWith('/predict')) {
      assert.deepEqual([...options.body.keys()], ['file']);
      assert.equal(options.body.get('file').name, 'leaf.jpg');
      return Response.json(fixture);
    }
    if (url.endsWith('/diseases'))
      return Response.json(labels.map((class_name) => ({ class_name })));
    return Response.json({ symptoms: ['Example'], prevention: [] });
  });
  const api = apiClient('http://fixture');
  assert.equal((await api.predict(photo, fresh())).kind, 'disease');
  assert.deepEqual(await api.diseases(fresh()), catalogue);
  assert.deepEqual((await api.disease(labels[12], fresh())).symptoms, [
    'Example',
  ]);
  assert.equal(calls[0], 'http://fixture/api/health');
});
test('incompatible service fails before any upload', async (t) => {
  const f = t.mock.method(globalThis, 'fetch', async () =>
    Response.json({
      status: 'ONLINE',
      model_loaded: true,
      num_classes: 10,
      supported_classes: [],
    }),
  );
  await assert.rejects(
    apiClient('http://fixture').predict({}, fresh()),
    err('readiness'),
  );
  assert.equal(f.mock.callCount(), 1);
});
test('closer-view requests carry a crop and preserve model uncertainty', async (t) => {
  const options = { crop: 'Tomato', focused: true };
  const photo = {
    file: new File(['leaf'], 'leaf.jpg', { type: 'image/jpeg' }),
    filename: 'leaf.jpg',
  };
  let response = {
    ...fixture,
    triage_level: 'UNCERTAIN',
    predicted_class: rejection,
    decision_reason: 'views_disagree',
    analysis_view: 'center',
  };
  t.mock.method(globalThis, 'fetch', async (url, request) => {
    if (url.endsWith('/health'))
      return Response.json({ status: 'ONLINE', model_loaded: true, num_classes: 16, supported_classes: labels });
    assert.equal(url, 'http://fixture/api/predict?crop=Tomato&view=center');
    assert.deepEqual([...request.body.keys()], ['file']);
    return Response.json(response);
  });
  const api = apiClient('http://fixture');
  const prediction = await api.predict(photo, fresh(), options);
  assert.equal(prediction.kind, 'uncertain');
  assert.equal(prediction.reason, 'views_disagree');
  response = { ...fixture, analysis_view: 'full' };
  await assert.rejects(api.predict(photo, fresh(), options), err('readiness'));
});
test('HTTP errors, invalid JSON, timeout and external abort remain distinct', async (t) => {
  const api = apiClient('http://fixture', 15);
  let action;
  t.mock.method(globalThis, 'fetch', async (_url, o) => action(o));
  for (const [response, kind] of [
    [new Response('', { status: 503 }), 'server'],
    [new Response('invalid JSON'), 'contract'],
  ]) {
    action = () => response;
    await assert.rejects(api.health(fresh()), err(kind));
  }
  action = () => {
    throw new TypeError('offline');
  };
  await assert.rejects(api.health(fresh()), err('network'));
  action = ({ signal }) =>
    new Promise((_, reject) =>
      signal.addEventListener('abort', () => reject(Error('aborted'))),
    );
  await assert.rejects(api.health(fresh()), err('timeout'));
  const c = new AbortController();
  const request = api.health(c.signal);
  c.abort();
  await assert.rejects(request, err('cancelled'));
});
