import React from 'react';
import { Platform, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { css } from '../lib/theme';
import { Later } from './Later';

type Props = { children: React.ReactNode; style?: StyleProp<ViewStyle> };

/** Only on a computer or a tablet, that is when the window is wide */
export function Wide({ children, style }: Props) {
  return Platform.OS === 'web' ? <Later width="wide" style={[style, css('wide')]}>{children}</Later> : null;
}

/** Only on a phone, and in the apps */
export function Narrow({ children, style }: Props) {
  return <Later width="narrow" style={[style, css('narrow')]}>{children}</Later>;
}

/** Side by side when there is room, and otherwise on top of each other. The first is wider if `lead` is set. */
export function Columns({ children, style, lead }: Props & { lead?: boolean }) {
  return <View style={[styles.columns, style, css(lead ? 'columns lead' : 'columns')]}>{children}</View>;
}

const styles = StyleSheet.create({ columns: { gap: 40 } });
