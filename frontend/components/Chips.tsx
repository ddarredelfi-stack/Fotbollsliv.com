import React from 'react';
import { ScrollView, StyleSheet, Text } from 'react-native';
import { colors, text } from '../lib/theme';
import { Press } from './Press';

interface Props {
  /** The value and the text of each. Undefined is for everything. */
  options: [string | undefined, string][];
  value?: string;
  onChange: (value?: string) => void;
  label: string;
  testID?: string;
}

/** Filters next to each other. The row can be pulled to the side if there is not room for all of them. */
export function Chips({ options, value, onChange, label, testID }: Props) {
  return (
    <ScrollView
      horizontal
      showsHorizontalScrollIndicator={false}
      role="group"
      aria-label={label}
      style={styles.row}
      contentContainerStyle={styles.content}
    >
      {options.map(([option, title]) => {
        const isChosen = option === value;
        return (
          <Press
            key={title}
            style={[styles.chip, isChosen && styles.chosen]}
            onPress={() => onChange(option)}
            isOn={isChosen}
            testID={testID && `${testID}-${option ?? 'all'}`}
          >
            <Text style={text(15, 500, isChosen ? colors.white : colors.ink)}>{title}</Text>
          </Press>
        );
      })}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  // Out to the edge of the screen on a phone
  row: { flexGrow: 0, marginHorizontal: -20 },
  content: { gap: 8, paddingHorizontal: 20, paddingVertical: 4 },
  chip: {
    minHeight: 44,
    justifyContent: 'center',
    paddingHorizontal: 16,
    borderRadius: 22,
    borderWidth: 1,
    borderColor: colors.edge,
  },
  chosen: { backgroundColor: colors.ink, borderColor: colors.ink },
});
