import { Image, Pressable, StyleSheet, Text, View } from 'react-native';
import { useRouter, useLocalSearchParams } from 'expo-router';
import { Screen } from '../components/Screen';
import { Body, Flow, Heading, Notice } from '../components/LeafUI';
import { Icon } from '../components/Icon';
import { Action } from '../components/Action';
import { crops } from '../constants/crops';
import { condition, cropName, messages } from '../services/domain';
import { diseaseList } from '../services/providers';
import { useResource } from '../hooks/useResource';
import { colors, sizes, space, type } from '../theme';

export default function Library() {
  const { crop } = useLocalSearchParams<{ crop?: string }>(),
    router = useRouter();
  const filter = crops.find((c) => c.name === crop)?.name || 'All';
  const { data, retry } = useResource(diseaseList);
  const ids =
    data.state === 'ready'
      ? data.value.filter((id) => filter === 'All' || cropName(id) === filter)
      : [];
  return (
    <Screen>
      <Flow>
        <Heading>Disease library</Heading>
        <Body>Browse the conditions covered for each crop.</Body>
        <View style={styles.filters}>
          {['All', ...crops.map((c) => c.name)].map((c) => {
            const active = c === filter;
            return (
              <Pressable
                key={c}
                accessibilityRole="button"
                accessibilityState={{ selected: active }}
                onPress={() => router.setParams({ crop: c })}
                style={({ pressed }) => [
                  styles.chip,
                  active && styles.active,
                  pressed && styles.pressed,
                ]}
              >
                {active && <Icon name="leaf" size={16} color={colors.paper} />}
                <Text style={[type.small, active && styles.white]}>{c}</Text>
              </Pressable>
            );
          })}
        </View>
        {data.state === 'loading' && <Notice>Loading disease profiles…</Notice>}
        {data.state === 'error' && (
          <>
            <Notice warning>{messages[data.issue]}</Notice>
            <Action label="Retry library" icon="book" onPress={retry} />
          </>
        )}
        {data.state === 'ready' && !ids.length && (
          <Body>No disease entries available for this selection.</Body>
        )}
        {crops.map((c) => {
          const list = ids.filter((id) => cropName(id) === c.name);
          if (!list.length) return null;
          return (
            <View key={c.name}>
              <View style={styles.group}>
                <Image
                  source={c.photo}
                  style={styles.thumb}
                  accessible={false}
                />
                <Text accessibilityRole="header" style={type.section}>
                  {c.name}
                </Text>
              </View>
              {list.map((id) => (
                <Pressable
                  key={id}
                  accessibilityRole="button"
                  onPress={() =>
                    router.navigate({
                      pathname: '/disease-details',
                      params: { id, from: 'library' },
                    })
                  }
                  style={({ pressed }) => [
                    styles.row,
                    pressed && styles.pressed,
                  ]}
                >
                  <Text style={[type.row, styles.label]}>{condition(id)}</Text>
                  <Icon name="arrow" size={16} />
                </Pressable>
              ))}
            </View>
          );
        })}
      </Flow>
    </Screen>
  );
}
const styles = StyleSheet.create({
  filters: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  chip: {
    minHeight: sizes.target,
    paddingHorizontal: space.md,
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.xs,
    borderRadius: sizes.radius,
    borderWidth: 1,
    borderColor: colors.line,
  },
  active: { backgroundColor: colors.primary, borderColor: colors.primary },
  white: { color: colors.paper },
  pressed: { opacity: 0.72 },
  thumb: { width: 48, height: 42, borderRadius: sizes.thumbnailRadius },
  group: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.md,
    marginVertical: space.sm,
  },
  row: {
    minHeight: sizes.action,
    flexDirection: 'row',
    alignItems: 'center',
    padding: space.sm,
    borderTopWidth: 1,
    borderColor: colors.line,
  },
  label: { flex: 1 },
});
