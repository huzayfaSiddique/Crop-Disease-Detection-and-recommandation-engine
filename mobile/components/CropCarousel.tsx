import type { PropsWithChildren } from 'react';
import { ScrollView, type StyleProp, type ViewStyle } from 'react-native';

export type CropCarouselProps = PropsWithChildren<{ contentStyle: StyleProp<ViewStyle> }>;

export function CropCarousel({ children, contentStyle }: CropCarouselProps) {
  return <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={contentStyle}>{children}</ScrollView>;
}
