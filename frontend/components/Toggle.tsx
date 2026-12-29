import React from 'react';
import { StyleSheet, View } from 'react-native';
import { colors, css } from '../lib/theme';
import { Press } from './Press';

/** Something that is on or off. The label says what. */
export function Toggle({ label, isOn, onChange, disabled, testID }: {
  label: string; isOn: boolean; onChange: (isOn: boolean) => void; disabled?: boolean; testID?: string;
}) {
  return (
    <Press
      role="switch"
      aria-label={label}
      aria-checked={isOn}
      disabled={disabled}
      onPress={() => onChange(!isOn)}
      style={styles.room}
      testID={testID}
    >
      <View style={[styles.track, isOn && styles.on, css('toggle')]}>
        <View style={[styles.knob, isOn && styles.right, css('toggle-knob')]} />
      </View>
    </Press>
  );
}

const styles = StyleSheet.create({
  room: { width: 58, height: 44, alignItems: 'center', justifyContent: 'center' },
  track: { width: 54, height: 32, borderRadius: 16, justifyContent: 'center', backgroundColor: colors.edge },
  on: { backgroundColor: colors.ink },
  knob: { width: 24, height: 24, marginLeft: 4, borderRadius: 12, backgroundColor: colors.white },
  right: { transform: [{ translateX: 22 }] },
});
