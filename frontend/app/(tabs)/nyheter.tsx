import React, { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  Linking,
  ActivityIndicator,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { useQuery } from '@tanstack/react-query';
import axios from 'axios';
import { API_BASE } from '../../lib/config';

const SOURCE_COLORS: Record<string, string> = {
  'Fotbolldirekt': '#3b82f6',
  'Bollsvenskan': '#10b981',
  'SVT Fotboll': '#ef4444',
};

function timeAgo(dateStr: string): string {
  const now = new Date();
  const date = new Date(dateStr);
  const diff = now.getTime() - date.getTime();
  const minutes = Math.floor(diff / 60000);
  if (minutes < 60) return `${minutes} min sedan`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} tim sedan`;
  const days = Math.floor(hours / 24);
  return `${days} dag${days > 1 ? 'ar' : ''} sedan`;
}

export default function NyheterScreen() {
  const [selectedSource, setSelectedSource] = useState<string>('Alla');

  const { data, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ['news'],
    queryFn: async () => {
      const res = await axios.get(`${API_BASE}/news`);
      return res.data;
    },
  });

  const items = data?.items || [];
  const sources = data?.sources || [];
  const allSources = ['Alla', ...sources.map((s: any) => s.name)];

  const filtered = selectedSource === 'Alla'
    ? items
    : items.filter((n: any) => n.source === selectedSource);

  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <ScrollView style={styles.scrollView} showsVerticalScrollIndicator={false}>
        {/* Header */}
        <View style={styles.header}>
          <View style={styles.headerIcon}>
            <Ionicons name="newspaper" size={28} color="#ffc107" />
          </View>
          <Text style={styles.headerTitle}>Nyheter</Text>
          <Text style={styles.headerSubtitle}>Live från svenska sportmedier</Text>
        </View>

        {/* Source Filter */}
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          style={styles.filterScroll}
          contentContainerStyle={styles.filterContainer}
        >
          {allSources.map((source: string) => (
            <TouchableOpacity
              key={source}
              style={[styles.filterChip, selectedSource === source && styles.filterChipActive]}
              onPress={() => setSelectedSource(source)}
              data-testid={`news-filter-${source}`}
            >
              {source !== 'Alla' && (
                <View style={[styles.filterDot, { backgroundColor: SOURCE_COLORS[source] || '#6b7280' }]} />
              )}
              <Text style={[styles.filterText, selectedSource === source && styles.filterTextActive]}>
                {source}
              </Text>
            </TouchableOpacity>
          ))}
        </ScrollView>

        {/* Stats bar */}
        <View style={styles.statsBar}>
          <Text style={styles.statsText}>{filtered.length} nyheter</Text>
          {data?.cached_at && (
            <Text style={styles.statsText}>Uppdaterad: {new Date(data.cached_at).toLocaleTimeString('sv-SE', { hour: '2-digit', minute: '2-digit' })}</Text>
          )}
        </View>

        {isLoading && <ActivityIndicator size="large" color="#ffc107" style={{ marginTop: 40 }} />}

        {/* News Items */}
        {filtered.map((item: any, index: number) => (
          <TouchableOpacity
            key={item.id || index}
            style={styles.newsCard}
            onPress={() => Linking.openURL(item.link)}
            data-testid={`news-item-${index}`}
          >
            <View style={styles.newsHeader}>
              <View style={[styles.sourceBadge, { backgroundColor: (SOURCE_COLORS[item.source] || '#6b7280') + '20' }]}>
                <View style={[styles.sourceDot, { backgroundColor: SOURCE_COLORS[item.source] || '#6b7280' }]} />
                <Text style={[styles.sourceText, { color: SOURCE_COLORS[item.source] || '#6b7280' }]}>
                  {item.source}
                </Text>
              </View>
              <Text style={styles.timeText}>{item.published ? timeAgo(item.published) : ''}</Text>
            </View>
            <Text style={styles.newsTitle}>{item.title}</Text>
            {item.summary && (
              <Text style={styles.newsSummary} numberOfLines={2}>{item.summary}</Text>
            )}
            <View style={styles.readMore}>
              <Text style={styles.readMoreText}>Läs mer</Text>
              <Ionicons name="open-outline" size={12} color="#ffc107" />
            </View>
          </TouchableOpacity>
        ))}

        {!isLoading && filtered.length === 0 && (
          <View style={styles.emptyState}>
            <Ionicons name="newspaper-outline" size={40} color="#1e3a5f" />
            <Text style={styles.emptyText}>Inga nyheter att visa</Text>
          </View>
        )}

        <View style={{ height: 40 }} />
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#0a1628' },
  scrollView: { flex: 1 },
  header: {
    alignItems: 'center',
    paddingTop: 20,
    paddingBottom: 16,
    paddingHorizontal: 16,
  },
  headerIcon: {
    width: 56,
    height: 56,
    borderRadius: 16,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 12,
  },
  headerTitle: { color: '#fff', fontSize: 24, fontWeight: 'bold' },
  headerSubtitle: { color: '#9ca3af', fontSize: 13, marginTop: 4 },
  filterScroll: { marginBottom: 12 },
  filterContainer: { paddingHorizontal: 16, gap: 8 },
  filterChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: 20,
    backgroundColor: '#0f172a',
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  filterChipActive: { backgroundColor: '#1e3a5f', borderColor: '#ffc107' },
  filterDot: { width: 8, height: 8, borderRadius: 4 },
  filterText: { color: '#9ca3af', fontSize: 13 },
  filterTextActive: { color: '#ffc107', fontWeight: '600' },
  statsBar: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    marginBottom: 12,
  },
  statsText: { color: '#6b7280', fontSize: 11 },
  newsCard: {
    marginHorizontal: 16,
    marginBottom: 12,
    backgroundColor: '#0f172a',
    borderRadius: 14,
    padding: 16,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  newsHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 10,
  },
  sourceBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 12,
  },
  sourceDot: { width: 6, height: 6, borderRadius: 3 },
  sourceText: { fontSize: 11, fontWeight: '600' },
  timeText: { color: '#6b7280', fontSize: 11 },
  newsTitle: { color: '#fff', fontSize: 15, fontWeight: '600', lineHeight: 21, marginBottom: 6 },
  newsSummary: { color: '#9ca3af', fontSize: 13, lineHeight: 18, marginBottom: 8 },
  readMore: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  readMoreText: { color: '#ffc107', fontSize: 12, fontWeight: '600' },
  emptyState: { alignItems: 'center', paddingVertical: 60, gap: 12 },
  emptyText: { color: '#6b7280', fontSize: 14 },
});
