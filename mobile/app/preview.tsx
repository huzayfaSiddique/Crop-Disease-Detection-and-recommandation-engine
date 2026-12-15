import { useCallback, useRef, useState } from 'react';
import { useFocusEffect, useRouter } from 'expo-router';
import { StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { Screen } from '../components/Screen';
import { Action } from '../components/Action';
import { Choice } from '../components/Choice';
import { PhotoActions } from '../components/PhotoActions';
import { PhotoStage } from '../components/PhotoStage';
import { Body, Flow, Heading, HomeAction, Notice } from '../components/LeafUI';
import { useScan } from '../state/Scan';
import { mode } from '../services/config';
import { crops } from '../constants/crops';
import { colors, panel, space, type } from '../theme';

const names = crops.map((crop) => crop.name);

export default function Preview() {
  const { photo, options, setOptions, start, pending, cancel, outcome } = useScan();
  const router = useRouter();
  const { width, fontScale } = useWindowDimensions();
  const wide = width >= 768 && fontScale <= 1.25;
  const [loaded, setLoaded] = useState('');
  const [failed, setFailed] = useState('');
  const ownsScan = useRef(false);

  useFocusEffect(useCallback(() => () => {
    if (ownsScan.current) {
      ownsScan.current = false;
      cancel();
    }
  }, [cancel]));

  useFocusEffect(useCallback(() => {
    if (!ownsScan.current || !outcome) return;
    ownsScan.current = false;
    const accepted = 'prediction' in outcome && ['disease', 'healthy'].includes(outcome.prediction.kind);
    router.navigate(accepted ? '/result' : '/uncertain');
  }, [outcome, router]));

  if (!photo) {
    return <Screen><Flow><Heading>Choose a photo</Heading><PhotoActions /><HomeAction /></Flow></Screen>;
  }

  const needsCrop = options.focused && !options.crop;
  const photoReady = loaded === photo.uri && failed !== photo.uri;
  const choices = options.focused ? names : [null, ...names];

  function cancelScan() {
    ownsScan.current = false;
    cancel();
  }

  return (
    <Screen wide={wide}>
      <Flow>
        <View style={styles.heading}>
          <Heading>{options.focused ? 'Review closer view' : 'Review your leaf photo'}</Heading>
          {wide && <View style={styles.back}><HomeAction label="Start over" /></View>}
        </View>
        {photo.sampleCrop && <Text style={type.small}>Sample photo · {photo.sampleCrop}</Text>}
        <View style={[styles.layout, wide && styles.columns]}>
          <View style={wide && styles.media}>
            <PhotoStage key={photo.uri} photo={photo} label="Your selected photo" height={wide ? 410 : 220}
              focused={options.focused && photoReady} pending={pending}
              onReady={() => setLoaded(photo.uri)} onFail={() => setFailed(photo.uri)} />
            {options.focused && (
              <Text style={[type.small, styles.legend]}>Solid: 70% center · Dashed: 85% center</Text>
            )}
          </View>
          <View style={[panel, styles.controls, wide && styles.side]}>
            <View style={styles.sections}>
              <Text accessibilityRole="header" aria-level={2} style={type.section}>Analysis view</Text>
              <View style={styles.segment}>
                <Choice label="Full photo" selected={!options.focused} disabled={pending}
                  onPress={() => setOptions({ ...options, focused: false })} segment />
                <Choice label="Closer view" selected={options.focused} disabled={pending}
                  onPress={() => setOptions({ ...options, focused: true })} segment />
              </View>
              <Body>{options.focused
                ? 'Use the center views when the leaf is surrounded by extra background.'
                : 'Select the crop if you know it. This holds matches for a different crop. Auto checks all five supported crops.'}</Body>
            </View>
            {failed === photo.uri && <Notice warning>This photo could not be opened.</Notice>}
            <View style={styles.sections}>
              <Text accessibilityRole="header" aria-level={2} style={type.section}>Crop</Text>
              <View style={styles.choices}>
                {choices.map((name) => (
                  <Choice key={name ?? 'auto'} label={name ?? 'Auto'} selected={options.crop === name} disabled={pending}
                    onPress={() => setOptions({ ...options, crop: name })} />
                ))}
              </View>
              {options.focused && (
                <Text accessibilityLiveRegion="polite" style={[type.small, needsCrop && styles.required]}>
                  {needsCrop ? 'Select the crop to continue.' : 'Selected crop: ' + options.crop}
                </Text>
              )}
            </View>
            {pending ? (
              <Action label="Cancel analysis" onPress={cancelScan} />
            ) : (
              <>
                <Action label={options.focused ? 'Analyze closer view' : 'Analyze leaf'}
                  hint={needsCrop ? 'Select the crop to continue.' : undefined} icon="scan" variant="primary"
                  disabled={!photoReady || needsCrop} onPress={() => {
                    if (start()) ownsScan.current = true;
                  }} />
                <Text style={type.small}>
                  {mode === 'mock' ? 'Demo mode keeps your photo on this device.'
                    : 'Your photo is sent to the scan service when you analyze it.'}
                </Text>
                <PhotoActions intent="replace" cropHint={options.crop ?? undefined} />
              </>
            )}
          </View>
        </View>
        {!wide && <View style={styles.back}><HomeAction label="Start over" /></View>}
      </Flow>
    </Screen>
  );
}

const styles = StyleSheet.create({
  heading: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center' },
  back: { alignSelf: 'flex-start' },
  layout: { gap: space.md },
  columns: { flexDirection: 'row', alignItems: 'flex-start', gap: space.lg },
  media: { flex: 1.35, minWidth: 0 },
  side: { flex: 1, minWidth: 0 },
  controls: { gap: space.md },
  sections: { gap: space.sm },
  segment: { flexDirection: 'row', padding: space.xs, gap: space.xs, backgroundColor: colors.canvas, borderRadius: 14 },
  choices: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  required: { color: colors.warning, fontWeight: '600' },
  legend: { marginTop: space.sm },
});
