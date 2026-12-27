import React, { useState } from 'react';
import { View, Text, StyleSheet, ScrollView, TouchableOpacity, ActivityIndicator } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { useQuery } from '@tanstack/react-query';
import axios from 'axios';
import { ErrorState } from '../components/ErrorState';
import { API_BASE } from '../lib/config';
import { goBack } from '../lib/navigation';

export default function BloggScreen() {
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const { data, isLoading, error } = useQuery({
    queryKey: ['blog'],
    queryFn: async () => {
      const res = await axios.get(`${API_BASE}/blog`);
      return res.data;
    },
  });

  const posts = data?.posts || [];

  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <ScrollView style={styles.scrollView} showsVerticalScrollIndicator={false}>
        <View style={styles.header}>
          <TouchableOpacity style={styles.backButton} onPress={goBack} testID="blog-back-btn">
            <Ionicons name="arrow-back" size={22} color="#fff" />
          </TouchableOpacity>
          <View>
            <Text style={styles.headerTitle}>Blogg</Text>
            <Text style={styles.headerSub}>Nyheter och analyser</Text>
          </View>
        </View>

        {isLoading && <ActivityIndicator size="large" color="#ffc107" style={{ marginTop: 40 }} />}

        {posts.map((post: any) => (
          <TouchableOpacity
            key={post.id}
            style={styles.postCard}
            onPress={() => setExpandedId(expandedId === post.id ? null : post.id)}
            testID={`blog-post-${post.id}`}
          >
            <View style={styles.dateBadge}>
              <Ionicons name="calendar-outline" size={12} color="#9ca3af" />
              <Text style={styles.dateText}>{post.published_at?.split('T')[0] || post.created_at?.split('T')[0] || ''}</Text>
              {post.category && <Text style={styles.categoryBadge}>{post.category}</Text>}
            </View>
            <Text style={styles.postTitle}>{post.title}</Text>
            <Text style={styles.postExcerpt}>{post.excerpt}</Text>

            {expandedId === post.id && (
              <View style={styles.expandedContent}>
                <View style={styles.divider} />
                <Text style={styles.contentText}>{post.content}</Text>
              </View>
            )}

            <View style={styles.readMore}>
              <Text style={styles.readMoreText}>
                {expandedId === post.id ? 'Visa mindre' : 'Läs mer'}
              </Text>
              <Ionicons
                name={expandedId === post.id ? 'chevron-up' : 'chevron-down'}
                size={14}
                color="#ffc107"
              />
            </View>
          </TouchableOpacity>
        ))}

        {error && !data && <ErrorState error={error} />}

        {data && posts.length === 0 && (
          <View style={styles.emptyState}>
            <Ionicons name="document-text-outline" size={40} color="#1e3a5f" />
            <Text style={styles.emptyText}>Inga blogginlägg just nu</Text>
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
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 16,
    paddingTop: 16,
    paddingBottom: 20,
    gap: 14,
  },
  backButton: {
    width: 40,
    height: 40,
    borderRadius: 10,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
  },
  headerTitle: { color: '#fff', fontSize: 22, fontWeight: 'bold' },
  headerSub: { color: '#9ca3af', fontSize: 13 },
  postCard: {
    marginHorizontal: 16,
    marginBottom: 16,
    backgroundColor: '#0f172a',
    borderRadius: 14,
    padding: 18,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  dateBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    marginBottom: 10,
  },
  dateText: { color: '#9ca3af', fontSize: 11 },
  categoryBadge: {
    backgroundColor: '#1e3a5f',
    color: '#ffc107',
    fontSize: 10,
    fontWeight: '600',
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 4,
    overflow: 'hidden',
    marginLeft: 6,
  },
  postTitle: { color: '#fff', fontSize: 16, fontWeight: 'bold', marginBottom: 8, lineHeight: 22 },
  postExcerpt: { color: '#9ca3af', fontSize: 13, lineHeight: 19 },
  expandedContent: { marginTop: 10 },
  divider: { height: 1, backgroundColor: '#1e3a5f', marginBottom: 12 },
  contentText: { color: '#d1d5db', fontSize: 14, lineHeight: 22 },
  readMore: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    marginTop: 12,
  },
  readMoreText: { color: '#ffc107', fontSize: 13, fontWeight: '600' },
  emptyState: { alignItems: 'center', paddingVertical: 60, gap: 12 },
  emptyText: { color: '#6b7280', fontSize: 14 },
});
