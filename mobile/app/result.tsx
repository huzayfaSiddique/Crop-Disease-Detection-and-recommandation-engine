import { useRouter } from 'expo-router';
import { Screen } from '../components/Screen';
import { Action } from '../components/Action';
import {
  Body,
  Demo,
  Flow,
  Fold,
  Heading,
  HomeAction,
  LeafImage,
  Notice,
} from '../components/LeafUI';
import { condition, cropName, percent } from '../services/domain';
import { useScan } from '../state/Scan';

export default function Result() {
  const { photo, outcome } = useScan(),
    router = useRouter();
  const p = outcome && 'prediction' in outcome ? outcome.prediction : null;
  if (!p || !photo || !['healthy', 'disease'].includes(p.kind))
    return (
      <Screen>
        <Flow>
          <Heading>Scan result</Heading>
          <Body>Start a scan to see a result.</Body>
          <HomeAction />
        </Flow>
      </Screen>
    );
  const healthy = p.kind === 'healthy';
  const hasDetails = !!(p.profile.symptoms.length || p.profile.prevention.length);
  const openLibrary = healthy || !hasDetails;
  return (
    <Screen>
      <Flow>
        <Demo />
        <Body>
          {cropName(p.id)} · {healthy ? 'Leaf check' : 'Possible condition'}
        </Body>
        <Heading>{healthy ? 'Healthy-looking leaf' : condition(p.id)}</Heading>
        <LeafImage
          compact
          label="Submitted photo"
          source={{ uri: photo.uri }}
        />
        <Notice warning={p.moderate}>
          {p.moderate ? 'Verify visible symptoms' : 'Model confidence'} ·{' '}
          {percent(p.confidence)}
        </Notice>
        <Body>
          {healthy
            ? 'The closest learned pattern is a healthy leaf. Look at other leaves if you see changes.'
            : 'This photo resembles the named condition. Compare the visible signs before taking action.'}
        </Body>
        {hasDetails && (
          <Notice>Educational information · review pending</Notice>
        )}
        {p.profile.pathogen && !healthy && (
          <Body>Associated cause in the profile: {p.profile.pathogen}.</Body>
        )}
        <Body>A score alone cannot confirm plant health.</Body>
        <Fold
          title="What to check next"
          initial
          lines={[
            'Compare both sides of the leaf and nearby plants. If damage persists, ask a local crop adviser.',
          ]}
        />
        <Fold title="Common symptoms" lines={p.profile.symptoms} />
        <Fold title="Prevention" lines={p.profile.prevention} />
        {!healthy && !hasDetails && (
          <Notice>
            Symptoms and prevention information are not yet available for this
            condition.
          </Notice>
        )}
        <Fold
          title="Other possible matches"
          lines={p.alternatives.map(
            (a) =>
              cropName(a.id) +
              ' · ' +
              condition(a.id) +
              ' · ' +
              percent(a.confidence),
          )}
        />
        <Action
          label={openLibrary ? 'View crop library' : 'Read disease details'}
          icon="book"
          onPress={() =>
            router.navigate(
              openLibrary
                ? { pathname: '/library', params: { crop: cropName(p.id) } }
                : { pathname: '/disease-details', params: { id: p.id } },
            )
          }
        />
        <Action
          label="Scan another leaf"
          icon="leaf"
          variant="primary"
          onPress={() => router.dismissTo('/')}
        />
        <HomeAction />
      </Flow>
    </Screen>
  );
}
