import { StyleSheet, Text } from 'react-native';
import { colors, sizes, space, type } from '../theme';
import { Icon, type IconName } from './Icon';
import { Interactive } from './Interactive';

type Variant = 'primary' | 'secondary' | 'text';

type Props = {
  label: string;
  icon?: IconName;
  variant?: Variant;
  onPress: () => void;
  disabled?: boolean;
  hint?: string;
};

export function Action({ label, icon, variant = 'secondary', onPress, disabled, hint }: Props) {
  const foreground = disabled ? colors.disabled : variant === 'primary' ? colors.paper : colors.primary;
  return (
    <Interactive
      accessibilityRole="button"
      accessibilityHint={hint}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed, hovered }) => [
        styles.button,
        styles[variant],
        (pressed || hovered) && (variant === 'primary' ? styles.primaryPressed : styles.pressed),
        disabled && styles.disabled,
      ]}
    >
      {icon && <Icon name={icon} color={foreground} />}
      <Text style={[type.row, styles.label, { color: foreground }]}>{label}</Text>
    </Interactive>
  );
}

const styles = StyleSheet.create({
  button: {
    minHeight: sizes.action,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: space.sm,
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
    borderRadius: sizes.radius,
  },
  label: { flexShrink: 1, textAlign: 'center' },
  primary: { backgroundColor: colors.primary },
  secondary: { backgroundColor: colors.paper, borderWidth: 1, borderColor: colors.line },
  text: { minHeight: sizes.target },
  primaryPressed: { backgroundColor: colors.primaryPressed },
  pressed: { backgroundColor: colors.positiveSurface },
  disabled: { backgroundColor: colors.disabledSurface, borderColor: colors.border },
});
