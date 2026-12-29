import React, { useSyncExternalStore } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { colors, css, text } from '../lib/theme';

const TIME = 3400; // Milliseconds

let current: string | undefined;
let timer: ReturnType<typeof setTimeout>;
const listeners = new Set<() => void>();

function show(message?: string) {
  current = message;
  listeners.forEach((listener) => listener());
}

/** Tells the user that something has happened. The words are gone again after a few seconds. */
export function notify(message?: string) {
  if (!message) return;
  clearTimeout(timer);
  show(message);
  timer = setTimeout(show, TIME);
}

const subscribe = (listener: () => void) => {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
};

/** There is one, in the frame around the pages. It is always there, or a screen reader would not say what comes in it. */
export function Notice() {
  const message = useSyncExternalStore(subscribe, () => current, () => undefined);
  return (
    <View role="status" aria-live="polite" pointerEvents="none" style={[styles.box, css('notice')]} testID="notice">
      {!!message && <Text style={[text(15, 500, colors.white, 1.4), styles.message]}>{message}</Text>}
    </View>
  );
}

const styles = StyleSheet.create({
  box: { position: 'absolute', left: 20, right: 20, bottom: 88, alignItems: 'center' },
  message: { paddingVertical: 12, paddingHorizontal: 20, borderRadius: 24, overflow: 'hidden', textAlign: 'center', backgroundColor: colors.ink },
});
