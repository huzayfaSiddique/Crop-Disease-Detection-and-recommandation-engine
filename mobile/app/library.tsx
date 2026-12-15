import { useLocalSearchParams, useRouter } from 'expo-router';
import { Image, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { Choice } from '../components/Choice';
import { Icon } from '../components/Icon';
import { Interactive } from '../components/Interactive';
import { Body, Heading } from '../components/LeafUI';
import { Screen } from '../components/Screen';
import { crops } from '../constants/crops';
import { condition, cropName } from '../services/domain';
import { fieldGuide, guideClasses } from '../constants/fieldGuides';
import { colors, panel, sizes, space, type } from '../theme';

const categories = ['All crops', ...crops.map((crop) => crop.name)] as const;

export default function Library() {
  const { crop } = useLocalSearchParams<{ crop?: string }>();
  const router = useRouter();
  const { width, fontScale } = useWindowDimensions();
  const twoColumns = width >= 768 && fontScale <= 1.25;
  const selected = crops.find((entry) => entry.name === crop)?.name ?? 'All crops';
  const visible = selected === 'All crops' ? crops : crops.filter((entry) => entry.name === selected);

  const cards = visible.map((entry) => (
    <View key={entry.name} style={[panel, styles.card]}>
      <View style={styles.crop}>
        <Image accessible={false} source={entry.photo} resizeMode="cover" style={styles.thumbnail} />
        <Text accessibilityRole="header" aria-level={2} style={[type.section, styles.cropName]}>{entry.name}</Text>
      </View>
      {guideClasses.filter((id) => cropName(id) === entry.name)
        .sort((a, b) => Number(a.endsWith('___Healthy')) - Number(b.endsWith('___Healthy')))
        .map((id) => {
          const title = id.endsWith('___Healthy') ? 'Healthy reference' : condition(id);
          return (
            <Interactive key={id} accessibilityRole="button" accessibilityLabel={`${entry.name} · ${title} field guide`}
              onPress={() => router.navigate({ pathname: '/disease-details', params: { id, from: 'library', filter: selected } })}
              style={({ pressed, hovered }) => [styles.guide, (pressed || hovered) && styles.guideActive]}>
              <View style={styles.guideText}>
                <Text style={type.row}>{title}</Text>
                <Text style={type.small}>{fieldGuide(id)?.cue}</Text>
              </View>
              <Icon name="arrow" size={16} color={colors.accent} />
            </Interactive>
          );
        })}
    </View>
  ));

  return (
    <Screen wide stickyHeaderIndices={[1]}>
      <View style={styles.intro}>
        <Heading>Crops explorer</Heading>
        <Body>Browse the conditions covered by the leaf scanner.</Body>
      </View>
      <View style={styles.sticky}>
        <View style={styles.filters}>
          {categories.map((name) => (
            <Choice key={name} label={name} selected={name === selected} onPress={() => router.setParams({ crop: name })} />
          ))}
        </View>
      </View>
      {twoColumns ? (
        <View style={styles.grid}>
          <View style={styles.stack}>{cards.filter((_, index) => index % 2 === 0)}</View>
          <View style={styles.stack}>{cards.filter((_, index) => index % 2 === 1)}</View>
        </View>
      ) : (
        <View style={styles.stack}>{cards}</View>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  intro: { gap: space.xs, marginBottom: space.sm },
  sticky: { backgroundColor: colors.canvas, paddingVertical: space.sm, marginBottom: space.sm },
  filters: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs, paddingHorizontal: 2, paddingVertical: 2 },
  grid: { flexDirection: 'row', gap: space.md, alignItems: 'flex-start' },
  stack: { flex: 1, gap: space.sm, minWidth: 0 },
  card: { gap: space.xs },
  crop: { flexDirection: 'row', alignItems: 'center', gap: space.md, marginBottom: space.xs },
  thumbnail: { width: 52, height: 44, borderRadius: sizes.thumbnailRadius },
  cropName: { flexShrink: 1 },
  guide: { minHeight: sizes.target, padding: space.sm, borderRadius: sizes.radius, backgroundColor: colors.canvas,
    flexDirection: 'row', alignItems: 'center', gap: space.sm },
  guideActive: { backgroundColor: colors.positiveSurface },
  guideText: { flex: 1, gap: 2 },
});
