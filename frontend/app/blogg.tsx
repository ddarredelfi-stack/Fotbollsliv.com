import React from 'react';
import { View, Text, StyleSheet, ScrollView, TouchableOpacity } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';

const BLOG_POSTS = [
  {
    id: '1',
    title: 'Så fungerar Super-Maratontabellen',
    date: '2025-01-15',
    excerpt: 'Super-Maratontabellen är en unik ranking som viktar resultat från alla svenska fotbollsdivisioner. Lag i Allsvenskan får 3x multiplikator medan Division 4 får 1x.',
    content: 'Super-Maratontabellen sammanställer resultat från hela den svenska fotbollspyramiden. Varje division har en viktningskoefficient som gör det möjligt att jämföra lag oavsett vilken nivå de spelar på. Allsvenskan (3.0x), Superettan (2.5x), Division 1 (2.0x), Division 2 (1.6x), Division 3 (1.2x), Division 4 (1.0x).',
  },
  {
    id: '2',
    title: 'Säsongen 2025 — Halvtidsrapport',
    date: '2025-06-30',
    excerpt: 'Med halva säsongen spelad kan vi konstatera att konkurrensen aldrig varit hårdare. Nästan 400 lag kämpar om placeringarna.',
    content: 'Den pågående säsongen har bjudit på många överraskningar. Flera lag från lägre divisioner har imponerat med starka resultat som ger dem höga viktade poäng i maratontabellen.',
  },
  {
    id: '3',
    title: 'Divisionsöversikt — Från Allsvenskan till Division 4',
    date: '2025-04-20',
    excerpt: 'En genomgång av alla sex divisioner i svensk fotboll och vad som skiljer dem åt.',
    content: 'Svensk fotboll sträcker sig över sex divisioner med sammanlagt nästan 400 lag. Från den professionella Allsvenskan med 16 lag till de lokala Division 4-lagen som representerar mindre samhällen runt om i Sverige.',
  },
  {
    id: '4',
    title: 'Skytteligan — Vilka jagar skyttekungen?',
    date: '2025-05-15',
    excerpt: 'En titt på skytteligan och de spelare som gör flest mål per match.',
    content: 'Skytteligan viktas på samma sätt som maratontabellen, vilket innebär att mål i Allsvenskan väger tyngre än mål i lägre divisioner. Trots det finns det alltid överraskande namn bland toppskyttarna.',
  },
];

export default function BloggScreen() {
  const [expandedId, setExpandedId] = React.useState<string | null>(null);

  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <ScrollView style={styles.scrollView} showsVerticalScrollIndicator={false}>
        <View style={styles.header}>
          <TouchableOpacity style={styles.backButton} onPress={() => router.back()} data-testid="blog-back-btn">
            <Ionicons name="arrow-back" size={22} color="#fff" />
          </TouchableOpacity>
          <View>
            <Text style={styles.headerTitle}>Blogg</Text>
            <Text style={styles.headerSub}>Artiklar om svensk fotboll</Text>
          </View>
        </View>

        {BLOG_POSTS.map((post) => (
          <TouchableOpacity
            key={post.id}
            style={styles.postCard}
            onPress={() => setExpandedId(expandedId === post.id ? null : post.id)}
            data-testid={`blog-post-${post.id}`}
          >
            <View style={styles.dateBadge}>
              <Ionicons name="calendar-outline" size={12} color="#9ca3af" />
              <Text style={styles.dateText}>{post.date}</Text>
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
});
