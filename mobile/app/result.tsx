import { useRouter } from 'expo-router';
import { StyleSheet, Text, View, useWindowDimensions, type DimensionValue } from 'react-native';
import { Screen } from '../components/Screen';
import { Action } from '../components/Action';
import { Demo, Flow, Fold, Heading, HomeAction } from '../components/LeafUI';
import { Icon } from '../components/Icon';
import { PhotoStage } from '../components/PhotoStage';
import { condition, cropName, percent } from '../services/domain';
import { useScan } from '../state/Scan';
import { colors, panel, sizes, space, type } from '../theme';

export default function Result() {
  const { photo, outcome } = useScan();
  const router = useRouter();
  const { width, fontScale } = useWindowDimensions();
  const wide = width >= 768 && fontScale <= 1.25;
  const match = outcome && 'prediction' in outcome ? outcome.prediction : null;

  if (!match || !photo || !['disease', 'healthy'].includes(match.kind)) {
    return <Screen><Flow><Heading>Start a scan to see a result</Heading><HomeAction /></Flow></Screen>;
  }

  const healthy = match.kind === 'healthy';
  const score = percent(match.confidence);
  const fill: DimensionValue = `${match.confidence * 100}%`;
  const tone = healthy ? colors.healthy : colors.disease;
  const surface = healthy ? colors.healthySurface : colors.diseaseSurface;
  const checks = healthy
    ? ['Check nearby leaves for discoloration or damage.', 'Scan a leaf with visible changes if you spot one.']
    : ['Compare both sides of the leaf with the visible symptoms.', 'Check nearby plants for similar changes.', 'Ask a local crop adviser if the damage persists.'];
  const alternatives = match.alternatives.map((entry) =>
    `${cropName(entry.id)} · ${condition(entry.id)} · ${percent(entry.confidence)}`);

  return (
    <Screen wide={wide}>
      <Flow>
        <Demo />
        <View style={[styles.summary, wide && styles.columns]}>
          <View style={[panel, styles.match, wide && styles.column]}>
            <Text style={[styles.badge, { color: tone, backgroundColor: surface }]}>
              {cropName(match.id)} · {healthy ? 'Healthy-looking leaf' : 'Possible condition'}
            </Text>
            <Heading>{healthy ? 'Leaf looks healthy' : condition(match.id)}</Heading>
            <View accessible accessibilityLabel={'Model confidence ' + score} style={styles.confidence}>
              <View style={styles.metrics}>
                <Text style={type.small}>Model confidence</Text>
                <Text style={[styles.score, { color: tone }]}>{score}</Text>
              </View>
              <View style={[styles.track, { backgroundColor: surface }]} aria-hidden>
                <View style={[styles.fill, { width: fill, backgroundColor: tone }]} />
              </View>
            </View>
            <Text style={type.small}>This score shows the strength of a model match. Use the leaf’s visible signs to guide your next step.</Text>
            {match.analyzedView === 'center' && <Text style={type.small}>Based on the closer view</Text>}
            {match.moderate && (
              <View style={styles.caution}>
                <Icon name="info" color={colors.warning} />
                <Text style={styles.cautionText}>Verify symptoms closely</Text>
              </View>
            )}
          </View>
          <View style={wide && styles.column}>
            <PhotoStage photo={photo} label="Your submitted leaf photo" height={wide ? 300 : 170} />
          </View>
        </View>
        <View style={[panel, styles.next]}>
          <Text accessibilityRole="header" aria-level={2} style={type.section}>What to check next</Text>
          {checks.map((step) => (
            <View key={step} style={styles.step}>
              <Icon name="check" size={17} color={colors.accent} />
              <Text style={[type.body, styles.stepText]}>{step}</Text>
            </View>
          ))}
          <Action label="Open field guide" icon="book" onPress={() =>
            router.navigate({ pathname: '/disease-details', params: { id: match.id, from: 'result' } })} />
          {match.profile.symptoms.length > 0 && <Text style={type.small}>Educational profile · review pending</Text>}
          <Fold title="Common symptoms" lines={match.profile.symptoms} />
          <Fold title="Other model matches" lines={alternatives} />
        </View>
        <View style={wide && styles.desktopAction}>
          <Action label="Scan another leaf" icon="scan" variant="primary" onPress={() => router.dismissTo('/')} />
        </View>
      </Flow>
    </Screen>
  );
}

const styles = StyleSheet.create({
  summary: { gap: space.md },
  columns: { flexDirection: 'row', alignItems: 'flex-start', gap: space.lg },
  column: { flex: 1, minWidth: 0 },
  match: { gap: space.md },
  badge: { ...type.small, alignSelf: 'flex-start', fontWeight: '700', borderRadius: 100, paddingHorizontal: space.sm, paddingVertical: space.xs },
  confidence: { gap: space.sm },
  metrics: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: space.xs },
  score: { ...type.section, fontVariant: ['tabular-nums'] },
  track: { height: 8, borderRadius: 4, overflow: 'hidden' },
  fill: { height: '100%', borderRadius: 4 },
  caution: { flexDirection: 'row', alignItems: 'center', gap: space.sm, backgroundColor: colors.amber,
    borderRadius: sizes.radius, padding: space.sm },
  cautionText: { ...type.row, flexShrink: 1, color: colors.warning },
  next: { gap: space.sm },
  step: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  stepText: { flex: 1 },
  desktopAction: { alignSelf: 'flex-start' },
});
