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
      <Icon name="info" color={warning ? colors.warning : colors.primary} />
      <Text accessibilityLiveRegion="polite" style={[type.body, styles.grow, warning && styles.warningText]}>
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
export function HomeAction({ label = 'Back to scan' }: { label?: string }) {
  const router = useRouter();
  return (
    <Action
      icon="back"
      label={label}
      variant="text"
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
  height,
}: {
  source: ImageSourcePropType;
  label: string;
  onReady?: () => void;
  onFail?: () => void;
  compact?: boolean;
  height?: number;
}) {
  return (
    <Image
      source={source}
      accessibilityLabel={label}
      accessible
      resizeMode="contain"
      onLoad={onReady}
      onError={onFail}
      style={[styles.photo, compact && styles.compact, height !== undefined && { height }]}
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
        aria-expanded={open}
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
    height: 236,
    backgroundColor: colors.positiveSurface,
    borderRadius: sizes.radius,
  },
  compact: { height: 158 },
  notice: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.md,
    padding: space.md,
    backgroundColor: colors.positiveSurface,
    borderRadius: sizes.radius,
    borderWidth: 1,
    borderColor: colors.border,
  },
  warning: { backgroundColor: colors.amber, borderColor: colors.amberBorder },
  warningText: { color: colors.warning },
  grow: { flex: 1 },
  demo: { ...type.small, color: colors.primary },
  fold: { borderTopWidth: 1, borderColor: colors.border },
  toggle: {
    flexDirection: 'row',
    alignItems: 'center',
    minHeight: sizes.target,
    gap: space.sm,
  },
  line: { marginBottom: space.sm },
});
