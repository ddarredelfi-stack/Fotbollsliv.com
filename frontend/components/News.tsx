import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { timeAgo } from '../lib/format';
import { colors, css, text } from '../lib/theme';
import { Press } from './Press';

export interface Article {
  id: string;
  source: string;
  title: string;
  summary: string;
  link: string;
  published: string;
}

/** Links to articles in other papers. The summary is only shown where there is room for it. */
export function NewsList({ items, withSummary, testID }: { items: Article[]; withSummary?: boolean; testID: string }) {
  return (
    <View role="list" style={withSummary && css('grid')}>
      {items.map((item, i) => (
        <View role="listitem" key={item.id} style={(withSummary || i > 0) && styles.line}>
          <Press href={item.link} style={styles.item} testID={`${testID}-${i}`}>
            <Text style={[text(withSummary ? 18 : 16, 600, colors.ink, 1.3), css('hover')]}>{item.title}</Text>
            {withSummary && !!item.summary && (
              <Text style={text(15, 400, colors.ink, 1.45)} numberOfLines={3}>{item.summary}</Text>
            )}
            <Text style={text(13, 400, colors.muted)}>
              {[item.source, timeAgo(item.published)].filter(Boolean).join(', ')}
            </Text>
          </Press>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  item: { minHeight: 60, justifyContent: 'center', paddingVertical: 10, gap: 3 },
  line: { borderTopWidth: 1, borderTopColor: colors.line },
});
