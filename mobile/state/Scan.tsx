import {
  createContext,
  useContext,
  useCallback,
  useRef,
  useEffect,
  useState,
  type PropsWithChildren,
} from 'react';
import {
  type Photo,
  type Prediction,
  type ScanOptions,
  defaultScanOptions,
  issueOf,
  type Issue,
} from '../services/domain';
import { release } from '../services/photo';
import { releasePhotoEdit, type PhotoEdit } from '../services/crop-photo';

import { predict } from '../services/providers';
import { requestSlot } from '../services/request-slot';

export type Outcome = { prediction: Prediction } | { issue: Issue };
function useSession() {
  const [originalPhoto, storePhoto] = useState<Photo | null>(null);
  const [photoEdit, storePhotoEdit] = useState<PhotoEdit | null>(null);
  const photo = photoEdit?.photo ?? originalPhoto;
  const [options, setOptions] = useState<ScanOptions>(defaultScanOptions);
  const setPhoto = useCallback((next: Photo | null, cropHint?: ScanOptions['crop']) => {
    storePhoto(next);
    storePhotoEdit(null);
    setOptions(next ? { ...defaultScanOptions, crop: next.sampleCrop ?? cropHint ?? null } : defaultScanOptions);
  }, []);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const setPhotoEdit = useCallback((next: PhotoEdit | null) => {
    storePhotoEdit(next);
    setOptions((current) => ({ ...current, focused: false }));
    setOutcome(null);
  }, []);
  useEffect(() => () => {
    if (originalPhoto) release(originalPhoto.uri);
  }, [originalPhoto]);
  useEffect(() => () => {
    if (photoEdit) releasePhotoEdit(photoEdit);
  }, [photoEdit]);
  const [pending, setPending] = useState(false);
  const slot = useRef(requestSlot()).current;
  const cancel = useCallback(() => {
    slot.cancel();
    setPending(false);
  }, [slot]);
  useEffect(() => cancel, [cancel]);
  function start(retry = false) {
    if (!photo || (options.focused && !options.crop)) return false;
    const owner = slot.begin();
    if (!owner) return false;
    setOutcome(null);
    setPending(true);
    predict(photo, retry, owner.signal, options).then(
      (prediction) => {
        if (slot.finish(owner)) {
          setPending(false);
          setOutcome({ prediction });
        }
      },
      (error) => {
        if (slot.finish(owner)) {
          setPending(false);
          setOutcome({ issue: issueOf(error) });
        }
      },
    );
    return true;
  }
  return { photo, originalPhoto, photoEdit, setPhoto, setPhotoEdit, options, setOptions, outcome, setOutcome, start, cancel, pending };
}
const Context = createContext<ReturnType<typeof useSession> | null>(null);
export function ScanProvider({ children }: PropsWithChildren) {
  return <Context.Provider value={useSession()}>{children}</Context.Provider>;
}
export function useScan() {
  const session = useContext(Context);
  if (!session) throw Error('ScanProvider required');
  return session;
}
