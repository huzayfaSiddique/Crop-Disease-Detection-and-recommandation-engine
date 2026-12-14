import { Text } from 'react-native';
import { Action } from './Action';
import { usePhotoActions } from '../hooks/usePhotoActions';
import { colors, type } from '../theme';

export function PhotoActions({ replace = false }: { replace?: boolean }) {
  const p = usePhotoActions();
  return (
    <>
      <Action
        label={replace ? 'Retake photo' : 'Take photo'}
        icon="camera"
        variant={replace ? 'secondary' : 'primary'}
        disabled={p.busy}
        onPress={() => p.choose('camera')}
      />
      <Action
        label={replace ? 'Choose another photo' : 'Choose from gallery'}
        icon="gallery"
        variant={replace ? 'guide' : 'secondary'}
        disabled={p.busy}
        onPress={() => p.choose('gallery')}
      />
      {!!p.message && (
        <Text
          accessibilityRole="alert"
          style={[type.body, { color: colors.error }]}
        >
          {p.message}
        </Text>
      )}
      {p.settings && (
        <Action
          label="Open app settings"
          icon="info"
          onPress={p.openSettings}
        />
      )}
    </>
  );
}
