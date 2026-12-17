import { useRouter } from 'expo-router';
import { Image, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { Action } from '../components/Action';
import { ConnectionStatus } from '../components/ConnectionStatus';
import { Icon, type IconName } from '../components/Icon';
import { Body, Flow, Heading } from '../components/LeafUI';
import { Screen } from '../components/Screen';
import { colors, panel, sizes, space, type } from '../theme';

const tips: { title: string; icon: IconName; points: { label: string; text: string }[] }[] = [
  {
    title: 'Taking a clear leaf photo',
    icon: 'camera',
    points: [
      {
        label: 'Fill the screen with one leaf',
        text: 'Hold your camera close so one flat leaf fills most of the view. If nearby leaves crowd the frame, use Crop photo first.',
      },
      {
        label: 'Use natural daylight',
        text: 'Step into bright shade or even daylight against soil, your palm, or a plain surface. Skip the camera flash in the dark.',
      },
      {
        label: 'Scan the leaf, not the fruit',
        text: 'This helper checks leaves from Chilli, Citrus, Potato, Tomato, and Wheat — avoid taking photos of fruits, pods, or flowers.',
      },
      {
        label: 'Keep spots sharp',
        text: 'Tap the leaf on screen to focus before snapping so spots, rings, or yellow patches stay easy to see.',
      },
    ],
  },
  {
    title: 'Choosing your view & crop',
    icon: 'scan',
    points: [
      { label: 'Full photo', text: 'Great when one clean leaf is already right in the center of your picture.' },
      { label: 'Closer view & Crop photo', text: 'When soil or stems fill the edges, crop tighter or pick Closer view to zoom in on the leaf markings.' },
      { label: 'Pick your crop when sure', text: 'Selecting Chilli, Citrus, Potato, Tomato, or Wheat prevents mix-ups between different crops.' },
    ],
  },
  {
    title: 'Making sense of your result',
    icon: 'pulse',
    points: [
      { label: 'When a condition shows up', text: 'Compare the listed signs with nearby leaves in your field before deciding how to treat the crop.' },
      { label: 'When the result is unclear', text: 'Crop closer to one leaf or retake in brighter daylight. If damage spreads fast, ask a local crop adviser.' },
    ],
  },
];

export default function Tips() {
  const router = useRouter();
  const { width, fontScale } = useWindowDimensions();
  const wide = width >= 768 && fontScale <= 1.25;
  return (
    <Screen wide>
      <Flow>
        <View style={styles.header}>
          <Heading>Scan tips</Heading>
          <View style={styles.backWrap}>
            <Action
              icon="back"
              label="Back"
              variant="text"
              onPress={() => (router.canGoBack() ? router.back() : router.dismissTo('/'))}
            />
          </View>
        </View>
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
  header: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: space.sm },
  backWrap: { alignSelf: 'flex-start' },
  grid: { gap: space.md },
  gridWide: { flexDirection: 'row', alignItems: 'flex-start' },
  column: { flex: 1, minWidth: 0 },
  card: { gap: space.sm },
  point: { paddingTop: space.sm, borderTopWidth: 1, borderColor: colors.border, gap: space.xs },
  label: { ...type.small, fontWeight: '700', color: colors.accent },
  example: { width: 70, height: 70, borderRadius: sizes.thumbnailRadius },
});
