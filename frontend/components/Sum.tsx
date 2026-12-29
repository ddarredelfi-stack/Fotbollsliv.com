import React from 'react';
import { StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';
import { colors, css, heading, text } from '../lib/theme';

type Part = [value: string, title: string] | string;

/** How something is counted, in large figures: [['49', 'poäng'], '×', ['2', 'Ettan'], '=', ['98,0', 'viktade poäng']] */
export function Sum({ parts, color = colors.ink, about = colors.muted, style, testID }: {
  parts: Part[]; color?: string; about?: string; style?: StyleProp<ViewStyle>; testID?: string;
}) {
  return (
    <View style={[styles.sum, css('sum'), style]} testID={testID}>
      {parts.map((part, i) => (typeof part === 'string' ? (
        <Text key={i} style={[text(26, 800, color, 1.85), css('sum-sign')]}>{part}</Text>
      ) : (
        <View key={i}>
          <Text style={[heading(48, color, 1), css('sum-number')]}>{part[0]}</Text>
          <Text style={[text(14, 400, about, 1.3), styles.title, css('sum-text')]}>{part[1]}</Text>
        </View>
      )))}
    </View>
  );
}

const styles = StyleSheet.create({
  sum: { flexDirection: 'row', flexWrap: 'wrap', columnGap: 14, rowGap: 10 },
  title: { marginTop: 5 },
});
