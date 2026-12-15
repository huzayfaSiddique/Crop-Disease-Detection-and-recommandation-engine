import { useRouter } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';
import { Action } from '../components/Action';
import { PhotoActions } from '../components/PhotoActions';
import { Body, Demo, Flow, Heading, HomeAction } from '../components/LeafUI';
import { PhotoStage } from '../components/PhotoStage';
import { Screen } from '../components/Screen';
import { crops } from '../constants/crops';
import { messages } from '../services/domain';
import { useScan } from '../state/Scan';
import { colors, panel, space, type } from '../theme';

const cropList = crops.map((crop) => crop.name).join(', ');

export default function Uncertain() {
  const { photo, outcome, options, setOptions, start } = useScan();
  const router = useRouter();

  if (!photo || !outcome) {
    return (
      <Screen>
        <Flow>
          <Heading>Start a scan to see a result</Heading>
          <HomeAction />
        </Flow>
      </Screen>
    );
  }

  const issue = 'issue' in outcome ? outcome.issue : null;
  const prediction = 'prediction' in outcome ? outcome.prediction : null;
  const unsupported = prediction?.kind === 'unsupported';
  const canRetry = issue !== null && issue !== 'invalid' && issue !== 'photo_content';
  const cropMismatch = prediction?.reason === 'crop_mismatch';
  const canTryCloser = !issue && !options.focused && !cropMismatch;
  const review = () => {
    if (canTryCloser) setOptions({ ...options, focused: true });
    router.dismissTo('/preview');
  };
  const title = issue
    ? {
        invalid: 'Choose a different image',
        photo_content: 'Photo has no visible detail',
        network: 'Connection lost',
        timeout: 'Scan timed out',
        server: 'Service unavailable',
        readiness: 'Service still starting',
        config: 'Service setup needed',
        contract: 'Unreadable response',
        missing: 'Information unavailable',
        cancelled: 'Scan cancelled',
      }[issue]
    : cropMismatch
      ? 'Check the selected crop'
      : 'No clear match';

  return (
    <Screen>
      <Flow>
        <Demo />
        <View style={[panel, styles.panel]}>
          <Text accessibilityLiveRegion="polite" style={[type.small, styles.status, issue && styles.error]}>
            {issue ? 'Scan interrupted' : 'Inconclusive scan'}
          </Text>
          <Heading>{title}</Heading>
          <Body>
            {issue
              ? messages[issue]
              : prediction?.reason === 'out_of_scope' || unsupported
                ? 'The scanner could not recognize this view. A supported leaf can still get this result.'
                : prediction?.guidance ?? (
                  options.focused ? 'The closer views did not produce a reliable match.'
                : 'The model did not find a strong enough match in this photo.')}
          </Body>
          <PhotoStage photo={photo} label="Your submitted photo" height={170} />
          {canRetry && (
            <>
              <Text style={type.small}>Your photo is ready to retry.</Text>
              <Action
                label="Retry analysis"
                icon="leaf"
                variant="primary"
                onPress={() => {
                  if (start(true)) router.replace('/analyzing');
                }}
              />
            </>
          )}
          {canTryCloser && unsupported && <Text style={type.small}>Supported crops: {cropList}.</Text>}
          {(canTryCloser || cropMismatch) && (
            <Action
              label={cropMismatch ? 'Review photo and crop' : 'Try a closer view'}
              icon="leaf"
              variant="primary"
              onPress={review}
            />
          )}
          <PhotoActions intent={canRetry || canTryCloser || cropMismatch ? 'replace' : 'recover'} />
          {!issue && options.focused && !cropMismatch && (
            <Action label="Review photo and crop" variant="text" onPress={review} />
          )}
        </View>
        <HomeAction label="Start over" />
      </Flow>
    </Screen>
  );
}

const styles = StyleSheet.create({
  panel: { gap: space.md },
  status: { color: colors.warning, backgroundColor: colors.amber, fontWeight: '700',
    paddingHorizontal: space.sm, paddingVertical: space.xs, borderRadius: 100, alignSelf: 'flex-start' },
  error: { color: colors.error, backgroundColor: colors.errorSurface },
});
