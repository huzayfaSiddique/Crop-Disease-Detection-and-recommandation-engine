import { useRouter } from 'expo-router';
import { Action } from '../components/Action';
import { PhotoActions } from '../components/PhotoActions';
import {
  Body,
  Demo,
  Flow,
  Heading,
  HomeAction,
  LeafImage,
  Notice,
} from '../components/LeafUI';
import { Screen } from '../components/Screen';
import { messages } from '../services/domain';
import { useScan } from '../state/Scan';

export default function Uncertain() {
  const { photo, outcome, start } = useScan(),
    router = useRouter();
  if (!photo || !outcome)
    return (
      <Screen>
        <Flow>
          <Heading>No scan yet</Heading>
          <HomeAction />
        </Flow>
      </Screen>
    );
  const issue = 'issue' in outcome ? outcome.issue : null;
  const unsupported =
    'prediction' in outcome && outcome.prediction.kind === 'unsupported';
  const title = issue
    ? {
        invalid: 'Choose another image',
        network: 'Connection lost',
        timeout: 'Scan timed out',
        server: 'Service unavailable',
        readiness: 'Service not ready',
        config: 'Service setup needed',
        contract: 'Unreadable response',
        missing: 'Information unavailable',
        cancelled: 'Scan cancelled',
      }[issue]
    : unsupported
      ? 'Try a supported leaf'
      : 'No confident match';
  return (
    <Screen>
      <Flow>
        <Demo />
        <Notice warning>
          {issue
            ? 'Scan interrupted'
            : unsupported
              ? 'Outside supported scope'
              : 'Uncertain result'}
        </Notice>
        <Heading>{title}</Heading>
        <Body>
          {issue
            ? messages[issue]
            : unsupported
              ? 'This could be a different crop or a non-leaf image. Choose a leaf from Chilli, Citrus, Potato, Tomato or Wheat.'
              : 'Even a clear photo can be difficult to identify. The model could not confidently match this leaf.'}
        </Body>
        <LeafImage
          compact
          label="Submitted photo"
          source={{ uri: photo.uri }}
        />
        {issue && issue !== 'invalid' ? (
          <>
            <Body>Your photo is still here.</Body>
            <Action
              label="Retry analysis"
              icon="leaf"
              variant="primary"
              onPress={() => {
                if (start(true)) router.replace('/analyzing');
              }}
            />
          </>
        ) : 'prediction' in outcome && outcome.prediction.tips.length ? (
          outcome.prediction.tips.map((tip) => <Body key={tip}>{tip}</Body>)
        ) : (
          <Body>
            For another scan, show one leaf in daylight and keep its markings in
            focus.
          </Body>
        )}
        <PhotoActions replace />
        <HomeAction />
      </Flow>
    </Screen>
  );
}
