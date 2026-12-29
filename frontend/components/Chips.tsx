import React from 'react';
import { ScrollView, StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';
import { colors, css, PAGE_PADDING, text } from '../lib/theme';
import { Press } from './Press';

/** Things to choose between, next to each other. On a phone the row can be pulled to the side to see all of them. */
export function Chips({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <ScrollView
      horizontal
      showsHorizontalScrollIndicator={false}
      role="group"
      aria-label={label}
      style={[styles.row, css('chips')]}
      contentContainerStyle={[styles.content, css('chips-in')]}
    >
      {children}
    </ScrollView>
  );
}

export function Chip({ title, isOn, onPress, testID }: {
  title: string; isOn: boolean; onPress: () => void; testID?: string;
}) {
  return (
    <Press style={[styles.chip, isOn ? styles.chosen : css('light-button')]} onPress={onPress} isOn={isOn} testID={testID}>
      <Text style={text(15, 650, isOn ? colors.white : colors.ink)}>{title}</Text>
    </Press>
  );
}

/** Two or more ways to see the same thing */
export function Switcher<T extends string>({ label, options, value, onChange, style, testID }: {
  label: string; options: [T, string][]; value: T; onChange: (value: T) => void; style?: StyleProp<ViewStyle>; testID?: string;
}) {
  return (
    <View role="group" aria-label={label} style={[styles.switcher, css('switcher'), style]}>
      {options.map(([option, title]) => (
        <Press
          key={option}
          style={[styles.option, option === value && styles.shown]}
          onPress={() => onChange(option)}
          isOn={option === value}
          testID={testID && `${testID}-${option}`}
        >
          <Text style={text(15, 700)}>{title}</Text>
        </Press>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  // Out to the edge of the screen on a phone
  row: { flexGrow: 0, marginHorizontal: -PAGE_PADDING },
  content: { gap: 8, paddingHorizontal: PAGE_PADDING, paddingTop: 2, paddingBottom: 8 },
  chip: { minHeight: 44, justifyContent: 'center', paddingHorizontal: 17, borderRadius: 22, backgroundColor: colors.surface },
  chosen: { backgroundColor: colors.ink },
  switcher: { flexDirection: 'row', alignSelf: 'flex-start', padding: 4, borderRadius: 26, backgroundColor: colors.surface },
  option: { minHeight: 44, justifyContent: 'center', paddingHorizontal: 18, borderRadius: 22 },
  shown: { backgroundColor: colors.white, boxShadow: '0 1px 4px rgba(0, 0, 0, 0.16)' },
});
