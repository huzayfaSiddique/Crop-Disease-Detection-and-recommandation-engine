import { ScrollView } from 'react-native';
import type { CropCarouselProps } from './CropCarousel';

export function CropCarousel({ children, contentStyle }: CropCarouselProps) {
  return (
    <div style={{ minWidth: 0 }}>
      <style>{'#supported-crop-strip { scrollbar-width: none; } #supported-crop-strip::-webkit-scrollbar { display: none; }'}</style>
      <ScrollView nativeID="supported-crop-strip" horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={contentStyle}>
        {children}
      </ScrollView>
    </div>
  );
}
