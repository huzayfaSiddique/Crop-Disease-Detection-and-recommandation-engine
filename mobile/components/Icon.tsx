import { Platform } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { colors, sizes } from '../theme';

const paths = {
  scan: 'M8 3H5a2 2 0 0 0-2 2v3m13-5h3a2 2 0 0 1 2 2v3M3 16v3a2 2 0 0 0 2 2h3m13-5v3a2 2 0 0 1-2 2h-3M8 15c-1.4-3.1.7-6 7.8-6.8-.3 5.4-2.7 8.1-5.9 7.3M8 17l5.6-5.6',
  crop: 'M6 2v14a2 2 0 0 0 2 2h14M2 6h14a2 2 0 0 1 2 2v14',
  leaf: 'M5 16C2.4 10 8.5 5.1 19.5 4.5c-.4 9.1-4 13.8-10.1 12.6M4 20l9.9-9.9',
  book: 'M12 6c-2.8-2.2-6.3-2.6-9-1v13c2.7-1.6 6.2-1.2 9 1 2.8-2.2 6.3-2.6 9-1V5c-2.7-1.6-6.2-1.2-9 1Zm0 0v13',
  camera: 'M4 7h3l2-3h6l2 3h3a1 1 0 0 1 1 1v11H3V8a1 1 0 0 1 1-1Zm8 3a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z',
  gallery: 'M3 4h18v16H3zM3 16l5-5 4 4 2.5-2.5L21 19M16 8h.01',
  back: 'm14 6-6 6 6 6',
  arrow: 'm10 6 6 6-6 6',
  info: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Zm0 8v5m0-8h.01',
  check: 'm5 12 4 4L19 6',
  upload: 'M12 15V3m-5 5 5-5 5 5M4 15v5h16v-5',
  sun: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Zm0-5v2m0 14v2M3 12h2m14 0h2M5.6 5.6 7 7m10 10 1.4 1.4M5.6 18.4 7 17M17 7l1.4-1.4',
  frame: 'M4 4h16v16H4zM8 8h8v8H8z',
  pulse: 'M3 12h4l3-6 4 12 3-6h4',
} as const;

export type IconName = keyof typeof paths;

export function Icon({ name, size = sizes.icon, color = colors.ink }: {
  name: IconName; size?: number; color?: string;
}) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" aria-hidden
      {...(Platform.OS === 'web' ? {} : { accessible: false })}>
      <Path d={paths[name]} stroke={color} strokeWidth={1.75} strokeLinecap="round" strokeLinejoin="round" fill="none" />
    </Svg>
  );
}
