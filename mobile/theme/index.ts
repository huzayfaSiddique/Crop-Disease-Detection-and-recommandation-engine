import { StyleSheet } from 'react-native';

export const colors = {
  primary: '#15803D',
  primaryPressed: '#166534',
  accent: '#15803D',
  paper: '#FFFFFF',
  canvas: '#F6F7F4',
  ink: '#111827',
  muted: '#526058',
  line: '#82988A',
  border: '#E4E8E2',
  positiveSurface: '#ECFDF3',
  studio: '#0D1512',
  amber: '#FEF3C7',
  amberBorder: '#FDE68A',
  warning: '#92400E',
  disease: '#B45309',
  diseaseSurface: '#FFFBEB',
  healthy: '#047857',
  healthySurface: '#ECFDF5',
  error: '#B91C1C',
  errorSurface: '#FEF2F2',
  disabled: '#586761',
  disabledSurface: '#EEF0ED',
};

export const space = { xs: 4, sm: 8, md: 16, page: 20, lg: 24, xl: 40 };

export const sizes = {
  radius: 12, cardRadius: 22, thumbnailRadius: 9, target: 48,
  action: 50, icon: 20, contentMax: 680, wideMax: 1080,
};

export const panel = {
  backgroundColor: colors.paper,
  borderColor: colors.border,
  borderWidth: 1,
  borderRadius: sizes.cardRadius,
  padding: space.md,
  boxShadow: '0px 2px 8px rgba(13, 21, 18, 0.045)',
} as const;

export const type = StyleSheet.create({
  title: { fontSize: 36, lineHeight: 42, letterSpacing: -0.72, fontWeight: '800', color: colors.ink },
  section: { fontSize: 21, lineHeight: 26, letterSpacing: -0.4, fontWeight: '700', color: colors.ink },
  body: { fontSize: 16, lineHeight: 24, color: colors.muted },
  row: { fontSize: 16, lineHeight: 22, fontWeight: '600', color: colors.ink },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
});
