import { Pressable, type PressableProps, type PressableStateCallbackType, type StyleProp, type ViewStyle } from 'react-native';

type Props = Omit<PressableProps, 'style'> & {
  style: (state: PressableStateCallbackType & { hovered: boolean }) => StyleProp<ViewStyle>;
};

export function Interactive({ style, ...props }: Props) {
  return <Pressable {...props} style={(state) => style({
    ...state,
    hovered: 'hovered' in state && state.hovered === true,
  })} />;
}
