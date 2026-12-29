import React, { useState } from 'react';
import { Modal, ScrollView, StyleSheet, Text } from 'react-native';
import { colors, text } from '../lib/theme';
import { Icon } from './Icon';
import { Press } from './Press';

export interface SelectProps {
  /** What it is that you choose */
  label: string;
  /** The value and the text of each */
  options: [string, string][];
  value: string;
  onChange: (value: string) => void;
  /** In the header of a table, where there is not room for a button */
  isPlain?: boolean;
  testID?: string;
}

/** One out of many. This is for the apps, and the site has Select.web.tsx. */
export function Select({ label, options, value, onChange, isPlain, testID }: SelectProps) {
  const [isOpen, setIsOpen] = useState(false);
  const chosen = options.find(([option]) => option === value)?.[1];
  return (
    <>
      <Press
        style={[styles.button, isPlain && styles.plain]}
        onPress={() => setIsOpen(true)}
        aria-label={`${label}: ${chosen}`}
        testID={testID}
      >
        <Text style={text(isPlain ? 14 : 15, isPlain ? 700 : 650)} numberOfLines={1}>{chosen}</Text>
        <Icon name="down" size={13} weight={4} />
      </Press>
      <Modal visible={isOpen} transparent animationType="fade" onRequestClose={() => setIsOpen(false)}>
        <Press style={styles.background} aria-label="Stäng" onPress={() => setIsOpen(false)}>
          <ScrollView style={styles.list}>
            {options.map(([option, title]) => (
              <Press
                key={option}
                style={styles.option}
                isOn={option === value}
                onPress={() => {
                  setIsOpen(false);
                  onChange(option);
                }}
              >
                <Text style={text(17, option === value ? 700 : 400)}>{title}</Text>
              </Press>
            ))}
          </ScrollView>
        </Press>
      </Modal>
    </>
  );
}

const styles = StyleSheet.create({
  button: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    minHeight: 44,
    maxWidth: 260,
    paddingHorizontal: 17,
    borderRadius: 22,
    backgroundColor: colors.surface,
  },
  plain: { paddingHorizontal: 0, backgroundColor: 'transparent' },
  background: { flex: 1, justifyContent: 'center', padding: 32, backgroundColor: 'rgba(20, 22, 26, 0.5)' },
  list: { flexGrow: 0, maxHeight: 480, borderRadius: 20, backgroundColor: colors.white },
  option: { minHeight: 52, paddingHorizontal: 20, justifyContent: 'center' },
});
