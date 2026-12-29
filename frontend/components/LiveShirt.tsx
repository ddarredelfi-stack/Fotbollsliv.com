import React from 'react';
import type { StyleProp, ViewStyle } from 'react-native';
import { Shirt } from './Shirt';

/** The colours and the pattern of a shirt, as backend/static/shirt.js wants them */
export type ShirtLook = Record<string, string | number>;

export interface LiveShirtProps {
  /** Black, unless something else is said */
  look?: ShirtLook;
  /** On the back. The number is 12, which is for the supporters. */
  name: string;
  /** One of our own in public/shirts, until the right one is drawn */
  standIn: string;
  label: string;
  style?: StyleProp<ViewStyle>;
}

/** A shirt that changes while somebody types. That takes a browser, see LiveShirt.web.tsx, so the apps have one that does not. */
export function LiveShirt({ standIn, label, style }: LiveShirtProps) {
  return <Shirt of={standIn} shadow label={label} style={style} />;
}
