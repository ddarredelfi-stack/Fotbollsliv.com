import React from 'react';
import { StyleSheet, View } from 'react-native';
import { API_BASE } from '../lib/config';
import { css } from '../lib/theme';
import type { ShirtProps } from './Shirt';

/** A browser gets the pictures that are about to be seen, and waits with the others. The apps have Shirt.tsx. */
export function Shirt({ of, size = 'large', label = '', shadow, isFirst, style }: ShirtProps) {
  const isOwn = !of.includes('/');
  const load = isFirst ? 'eager' : 'lazy';
  return (
    <View style={[styles.shirt, css('shirt'), style]}>
      {shadow && <img className="shadow" src="/shirts/shadow.webp" alt="" loading={load} />}
      <img
        src={isOwn ? `/shirts/${of}.webp` : `${API_BASE}/shirts/${size}/${of}`}
        alt={label}
        loading={load}
        fetchPriority={isFirst ? 'high' : undefined}
        decoding="async"
      />
    </View>
  );
}

const styles = StyleSheet.create({ shirt: { aspectRatio: 900 / 946 } });
