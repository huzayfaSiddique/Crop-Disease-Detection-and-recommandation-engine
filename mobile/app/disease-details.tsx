import { useCallback } from 'react';
import { useLocalSearchParams, useRouter } from 'expo-router';
import {
  Body,
  Flow,
  Fold,
  Heading,
  LeafImage,
  Notice,
} from '../components/LeafUI';
import { Screen } from '../components/Screen';
import { Action } from '../components/Action';
import { useResource } from '../hooks/useResource';
import { catalogue, condition, cropName, messages } from '../services/domain';
import { diseaseDetail } from '../services/providers';
import { mode } from '../services/config';
import { septoria } from '../services/mock';

export default function DiseaseDetails() {
  const { id = '', from } = useLocalSearchParams<{
      id?: string;
      from?: string;
    }>(),
    router = useRouter();
  const { data, retry } = useResource(
    useCallback((s: AbortSignal) => diseaseDetail(id, s), [id]),
  );
  const known = catalogue.includes(id);
  return (
    <Screen>
      <Flow>
        <Body>{known ? cropName(id) + ' · ' : ''}Disease library</Body>
        <Heading>{known ? condition(id) : 'Profile unavailable'}</Heading>
        {id === septoria && (
          <LeafImage
            compact
            label="Repository example of a spotted tomato leaf"
            source={require('../assets/leaf-example.jpg')}
          />
        )}
        {data.state === 'loading' && <Notice>Loading information…</Notice>}
        {data.state === 'error' && (
          <>
            <Notice warning>{messages[data.issue]}</Notice>
            {data.issue !== 'missing' && (
              <Action label="Try again" icon="book" onPress={retry} />
            )}
          </>
        )}
        {data.state === 'ready' && (
          <>
            <Notice>
              {mode === 'mock'
                ? 'Educational example · pending review'
                : 'Educational information from the pilot library · review pending'}
            </Notice>
            {data.value.pathogen && (
              <Body>Associated cause: {data.value.pathogen}.</Body>
            )}
            {!data.value.symptoms.length && !data.value.prevention.length && (
              <Notice>Detailed information is currently unavailable.</Notice>
            )}
            <Fold title="Common symptoms" lines={data.value.symptoms} initial />
            <Fold title="Prevention" lines={data.value.prevention} />
            <Fold
              title="Next steps"
              lines={[
                'Compare nearby leaves. Ask a local crop adviser if you are unsure.',
              ]}
            />
          </>
        )}
        <Action
          label="Back to library"
          icon="book"
          onPress={() =>
            from === 'library' && router.canGoBack()
              ? router.back()
              : router.navigate('/library')
          }
        />
      </Flow>
    </Screen>
  );
}
