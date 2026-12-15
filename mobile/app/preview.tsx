import { useState } from 'react';
import { useRouter } from 'expo-router';
import { Screen } from '../components/Screen';
import { Action } from '../components/Action';
import { PhotoActions } from '../components/PhotoActions';
import { Body, Flow, Heading, LeafImage, Notice } from '../components/LeafUI';
import { useScan } from '../state/Scan';
import { mode } from '../services/config';

export default function Preview() {
  const { photo, start } = useScan(),
    router = useRouter();
  const [loaded, setLoaded] = useState(''),
    [failed, setFailed] = useState('');
  return (
    <Screen>
      <Flow>
        <Heading>Check your photo</Heading>
        <Body>
          For best results, center one leaf in natural daylight with clear
          markings and a simple background.
        </Body>
        {photo ? (
          <LeafImage
            key={photo.uri}
            source={{ uri: photo.uri }}
            label="Your selected photo"
            onReady={() => setLoaded(photo.uri)}
            onFail={() => setFailed(photo.uri)}
          />
        ) : (
          <Notice>Choose a photo to start.</Notice>
        )}
        {photo && failed === photo.uri && (
          <Notice warning>
            This photo cannot be opened. Choose another image.
          </Notice>
        )}
        <Notice>
          {mode === 'mock'
            ? 'Demo mode · Analysis will show a simulated result. Your photo stays on this device.'
            : 'Analyze leaf sends this photo to the scan service to check for a possible match.'}
        </Notice>
        <Action
          label="Analyze leaf"
          icon="leaf"
          variant="primary"
          disabled={!photo || photo.uri !== loaded || photo.uri === failed}
          onPress={() => {
            if (start()) router.navigate('/analyzing');
          }}
        />
        <PhotoActions replace={!!photo} />
      </Flow>
    </Screen>
  );
}
