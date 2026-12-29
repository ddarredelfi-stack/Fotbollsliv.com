import React from 'react';
import { Platform, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { css, PAGE_PADDING } from '../lib/theme';
import { Later } from './Later';

const isWeb = Platform.OS === 'web';

type Props = { children: React.ReactNode; style?: StyleProp<ViewStyle> };

/** Only on a computer or a tablet, that is when the window is wide */
export function Wide({ children, style }: Props) {
  return isWeb ? <Later width="wide" style={[style, css('wide')]}>{children}</Later> : null;
}

/** Only on a phone, and in the apps */
export function Narrow({ children, style }: Props) {
  return <Later width="narrow" style={[style, css('narrow')]}>{children}</Later>;
}

/** The room at the sides, on a page where something else goes all the way out to the edges. See isFull in Page.web.tsx. */
export function Inner({ children, style }: Props) {
  return <View style={[isWeb ? css('page') : styles.inner, style]}>{children}</View>;
}

/** One of the parts of a page, with some air above it */
export function Part({ children, style }: Props) {
  return <View style={[styles.part, css('part'), style]}>{children}</View>;
}

/** Side by side when there is room, and otherwise on top of each other. The first is a little wider, unless `isEven`. */
export function Columns({ children, style, isEven }: Props & { isEven?: boolean }) {
  return <View style={[style, css(isEven ? 'columns even' : 'columns')]}>{children}</View>;
}

const styles = StyleSheet.create({
  inner: { paddingHorizontal: PAGE_PADDING },
  part: { paddingTop: 44 },
});
