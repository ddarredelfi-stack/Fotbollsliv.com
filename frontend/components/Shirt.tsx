import React from 'react';
import { Image, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { API_BASE } from '../lib/config';

export interface ShirtProps {
  /** The end of the address that the server gives a shirt, or the name of one of our own in public/shirts */
  of: string;
  /** How many pixels it has: "row" is enough for a list and "small" for the locker room */
  size?: 'large' | 'small' | 'row';
  /** What the number on the back says, when nothing else on the page does */
  label?: string;
  /** The shirt hangs in front of a wall */
  shadow?: boolean;
  /** Seen as soon as the page is opened */
  isFirst?: boolean;
  style?: StyleProp<ViewStyle>;
}

const OWN: Record<string, number> = {
  empty: require('../public/shirts/empty.webp'),
  'empty-row': require('../public/shirts/empty-row.webp'),
  gone: require('../public/shirts/gone.webp'),
  own: require('../public/shirts/own.webp'),
  question: require('../public/shirts/question.webp'),
  yours: require('../public/shirts/yours.webp'),
};

/** The back of a shirt, with the number and the name. The server draws them, see shirts.py there. */
export function Shirt({ of, size = 'large', label, shadow, style }: ShirtProps) {
  return (
    <View style={[styles.shirt, style]}>
      {shadow && <Image source={require('../public/shirts/shadow.webp')} style={styles.shadow} />}
      <Image
        source={OWN[of] ?? { uri: `${API_BASE}/shirts/${size}/${of}` }}
        style={StyleSheet.absoluteFill}
        aria-label={label}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  shirt: { aspectRatio: 900 / 946 },
  // Larger than the shirt, since the light comes from the front and the right
  shadow: { position: 'absolute', width: '166%', height: '173.7%', left: '-33%', top: '-41.6%' },
});
