import React from 'react';
import { View, type StyleProp, type ViewStyle } from 'react-native';

export interface LaterProps {
  children: React.ReactNode;
  style?: StyleProp<ViewStyle>;
  /** Only for windows that are this wide. Something else has to hide it in the others, see Wide and Narrow in Layout.tsx. */
  width?: 'wide' | 'narrow';
}

/** For what is further down on a long page. It only makes a difference on the web, see Later.web.tsx. */
export function Later({ children, style }: LaterProps) {
  return <View style={style}>{children}</View>;
}
