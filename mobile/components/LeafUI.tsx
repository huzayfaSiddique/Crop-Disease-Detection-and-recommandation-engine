import { useState, type PropsWithChildren } from 'react';
import {
  Image,
  type ImageSourcePropType,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { useRouter } from 'expo-router';
import { colors, sizes, space, type } from '../theme';
import { Icon } from './Icon';
import { Action } from './Action';
import { mode } from '../services/config';

export function Flow({ children }: PropsWithChildren) {
  return <View style={styles.flow}>{children}</View>;
}
export function Heading({ children }: PropsWithChildren) {
  return (
    <Text accessibilityRole="header" style={type.title}>
      {children}
    </Text>
  );
}
export function Body({ children }: PropsWithChildren) {
  return <Text style={type.body}>{children}</Text>;
}
export function Notice({
  children,
  warning = false,
}: PropsWithChildren<{ warning?: boolean }>) {
  return (
    <View style={[styles.notice, warning && styles.warning]}>
      <Icon name="info" />
      <Text accessibilityLiveRegion="polite" style={[type.row, styles.grow]}>
        {children}
      </Text>
    </View>
  );
}
export function Demo() {
  return mode === 'mock' ? (
    <Text style={styles.demo}>Demonstration · simulated result</Text>
  ) : null;
}
export function HomeAction() {
  const router = useRouter();
  return (
    <Action
      icon="back"
      label="Return to Home"
      variant="guide"
      onPress={() => router.dismissTo('/')}
    />
  );
}
export function LeafImage({
  source,
  label,
  onReady,
  onFail,
  compact = false,
}: {
  source: ImageSourcePropType;
  label: string;
  onReady?: () => void;
  onFail?: () => void;
  compact?: boolean;
}) {
  return (
    <Image
      source={source}
      accessibilityLabel={label}
      accessible
      resizeMode="contain"
      onLoad={onReady}
      onError={onFail}
      style={[styles.photo, compact && styles.compact]}
    />
  );
}
export function Fold({
  title,
  lines,
  initial = false,
}: {
  title: string;
  lines: string[];
  initial?: boolean;
}) {
  const [open, setOpen] = useState(initial);
  if (!lines.length) return null;
  return (
    <View style={styles.fold}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={title}
        accessibilityState={{ expanded: open }}
        onPress={() => setOpen(!open)}
        style={styles.toggle}
      >
        <Text style={[type.row, styles.grow]}>{title}</Text>
        <Text style={type.section}>{open ? '−' : '+'}</Text>
      </Pressable>
      {open &&
        lines.map((s, i) => (
          <Text key={i} style={[type.body, styles.line]}>
            {s}
          </Text>
        ))}
    </View>
  );
}
const styles = StyleSheet.create({
  flow: { gap: space.md },
  photo: {
    width: '100%',
    aspectRatio: 1.42,
    maxHeight: 310,
    backgroundColor: colors.positiveSurface,
    borderRadius: sizes.radius,
  },
  compact: { aspectRatio: 2.3, maxHeight: 185 },
  notice: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.md,
    padding: space.md,
    backgroundColor: colors.positiveSurface,
    borderRadius: sizes.radius,
  },
  warning: { backgroundColor: colors.amber },
  grow: { flex: 1 },
  demo: { ...type.small, color: colors.primary },
  fold: { borderTopWidth: 1, borderColor: colors.line },
  toggle: {
    flexDirection: 'row',
    alignItems: 'center',
    minHeight: sizes.target,
    gap: space.sm,
  },
  line: { marginBottom: space.sm },
});
