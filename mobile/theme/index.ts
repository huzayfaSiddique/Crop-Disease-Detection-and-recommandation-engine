import { StyleSheet } from 'react-native';

export const colors = {
  primary: '#154E36', paper: '#FFFFFF', ink: '#142E25', muted: '#394C43',
  line: '#A7B5AC', positiveSurface: '#EAF2E9', amber: '#FFF0AE',
  amberBorder: '#AB9250', warning: '#44350C', error: '#8F241F', disabled: '#616A61',
};
export const space = { xs: 4, sm: 8, md: 14, page: 18, lg: 24 };
export const sizes = {
  radius: 9, thumbnailRadius: 4, target: 48, action: 58, source: 72,
  icon: 22, sourceIcon: 30, brandMark: 32, contentMax: 540,
};
export const type = StyleSheet.create({
  title: { fontSize: 37, lineHeight: 42, letterSpacing: -1.5, fontWeight: '800', color: colors.ink },
  section: { fontSize: 22, fontWeight: '700', color: colors.ink },
  body: { fontSize: 18, lineHeight: 27, color: colors.muted },
  action: { fontSize: 20, fontWeight: '700', color: colors.ink },
  row: { fontSize: 17, fontWeight: '700', color: colors.ink },
  small: { fontSize: 16, fontWeight: '600', color: colors.muted },
});
