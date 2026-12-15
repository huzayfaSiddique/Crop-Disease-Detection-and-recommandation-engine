import { Image, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { ConnectionStatus } from '../components/ConnectionStatus';
import { Icon, type IconName } from '../components/Icon';
import { Body, Flow, Heading } from '../components/LeafUI';
import { Screen } from '../components/Screen';
import { colors, panel, sizes, space, type } from '../theme';

const tips: { title: string; icon: IconName; points: { label: string; text: string }[] }[] = [
  {
    title: 'Taking a useful leaf photo',
    icon: 'camera',
    points: [
      { label: 'Do', text: 'Use daylight and a plain background. Fill most of the photo with one leaf.' },
      { label: 'Avoid', text: 'Blur, glare, and several overlapping leaves. Keep the markings visible.' },
    ],
  },
  {
    title: 'Full photo vs. Closer view',
    icon: 'scan',
    points: [
      { label: 'Full photo', text: 'Start here if the leaf is already prominent. Choose Auto if you are unsure of the crop.' },
      { label: 'Closer view', text: 'Use the two center frames when there is extra background. Select the crop and check that the markings are inside the frames.' },
    ],
  },
  {
    title: 'Understanding confidence and uncertainty',
    icon: 'pulse',
    points: [
      { label: 'Possible match', text: 'Confidence shows how strongly the model favored a result. Check visible symptoms before deciding what to do.' },
      { label: 'No clear match', text: 'Try a closer view or take a new photo. Ask a local crop adviser if damage persists.' },
    ],
  },
];

export default function Tips() {
  const { width, fontScale } = useWindowDimensions();
  const wide = width >= 768 && fontScale <= 1.25;
  return (
    <Screen wide>
      <Flow>
        <Heading>Scan tips</Heading>
        <View style={[styles.grid, wide && styles.gridWide]}>
          {tips.map((tip, index) => (
            <View key={tip.title} style={[panel, styles.card, wide && styles.column]}>
              <Icon name={tip.icon} color={colors.accent} size={24} />
              <Text accessibilityRole="header" aria-level={2} style={type.section}>{tip.title}</Text>
              {index === 0 && <Image accessible accessibilityLabel="Single leaf with visible markings"
                source={require('../assets/leaf-example.jpg')} style={styles.example} />}
              {tip.points.map(({ label, text }) => (
                <View key={label} style={styles.point}>
                  <Text style={styles.label}>{label}</Text>
                  <Body>{text}</Body>
                </View>
              ))}
            </View>
          ))}
        </View>
        <View style={[panel, styles.card]}>
          <Text accessibilityRole="header" aria-level={2} style={type.section}>Connection and mode</Text>
          <ConnectionStatus />
        </View>
      </Flow>
    </Screen>
  );
}

const styles = StyleSheet.create({
  grid: { gap: space.md },
  gridWide: { flexDirection: 'row', alignItems: 'flex-start' },
  column: { flex: 1, minWidth: 0 },
  card: { gap: space.sm },
  point: { paddingTop: space.sm, borderTopWidth: 1, borderColor: colors.border, gap: space.xs },
  label: { ...type.small, fontWeight: '700', color: colors.accent },
  example: { width: 70, height: 70, borderRadius: sizes.thumbnailRadius },
});
