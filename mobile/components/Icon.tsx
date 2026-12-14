import { Image } from 'react-native';
import { colors, sizes } from '../theme';

const icons = {
  leaf: require('../assets/icons/leaf.png'), book: require('../assets/icons/book.png'),
  camera: require('../assets/icons/camera.png'), gallery: require('../assets/icons/gallery.png'),
  back: require('../assets/icons/back.png'), arrow: require('../assets/icons/arrow.png'),
  info: require('../assets/icons/info.png'),
};
export type IconName = keyof typeof icons;
export function Icon({ name, size = sizes.icon, color = colors.ink }: {
  name: IconName; size?: number; color?: string;
}) {
  return <Image accessible={false} source={icons[name]} resizeMode="contain"
    style={{ width: size, height: size, tintColor: color }} />;
}
