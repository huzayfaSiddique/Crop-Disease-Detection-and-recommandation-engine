import { Screen } from '../components/Screen';
import { PhotoActions } from '../components/PhotoActions';
import { Body, Flow, Heading, LeafImage, Notice } from '../components/LeafUI';

export default function PhotoSelection() {
  return (
    <Screen>
      <Flow>
        <Heading>Choose a photo</Heading>
        <Body>Show one clearly visible leaf.</Body>
        <LeafImage
          compact
          source={require('../assets/leaf-example.jpg')}
          label="Example of one leaf photographed against a plain background"
        />
        <Notice>Good light, sharp details</Notice>
        <Body>
          Use daylight and a simple background. Focus on the leaf and include
          the spots or changes you want to check.
        </Body>
        <PhotoActions />
      </Flow>
    </Screen>
  );
}
