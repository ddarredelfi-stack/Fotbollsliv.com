import React, { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  Linking,
  RefreshControl,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';

// Mock news data based on fotbollsliv.com structure
const NEWS_DATA = [
  {
    id: '1',
    source: 'Fotbolldirekt',
    title: 'Landslagets bakslag: Stjärnan lämnar samlingen',
    summary: 'Ersätts inte',
    time: '-217 min',
    url: 'https://fotbolldirekt.se/damlandslaget/landslagets-bakslag-stjarnan-lamnar-samlingen/',
    color: '#3b82f6',
  },
  {
    id: '2',
    source: 'Fotbolldirekt',
    title: 'Uppgifter: 27-åringen inte en del av Milans planer',
    summary: 'Kan säljas i sommar',
    time: '-196 min',
    url: 'https://fotbolldirekt.se/silly-season/uppgifter-27-aringen-inte-en-del-av-milans-planer/',
    color: '#3b82f6',
  },
  {
    id: '3',
    source: 'SVT Fotboll',
    title: 'Lamine Yamals nya succé: Drömmål och karriärens första hattrick',
    summary: '18-åringen stod för karriärens första hattrick hemma mot Villarreal',
    time: '13 tim sedan',
    url: 'https://www.svt.se/sport/fotboll/lamine-yamals-nya-succe-drommal-och-karriarens-forsta-hattrick',
    color: '#ef4444',
  },
  {
    id: '4',
    source: 'SVT Fotboll',
    title: 'Klart: Magnus Eriksson fortsätter som fotbollsexpert i SVT',
    summary: 'Nu är det klart att Magnus Eriksson fortsätter som fotbollsexpert i SVT',
    time: '19 tim sedan',
    url: 'https://www.svt.se/sport/fotboll/klart-magnus-eriksson-fortsatter-som-fotbollsexpert-i-svt',
    color: '#ef4444',
  },
  {
    id: '5',
    source: 'Bollsvenskan',
    title: 'Djurgården säljer 4000 biljetter till GAIS borta',
    summary: 'Djurgården har sålt över 4000 biljetter på bortasektionerna på Gamla Ullevi',
    time: '1 dag sedan',
    url: 'https://bollsvenskan.se',
    color: '#10b981',
  },
  {
    id: '6',
    source: 'Fotbolldirekt',
    title: 'Uppgifter: Achraf Dari till Malmö FF',
    summary: 'Rör sig om ett lån',
    time: '-45 min',
    url: 'https://fotbolldirekt.se/silly-season/uppgifter-achraf-dari-till-malmo-ff/',
    color: '#3b82f6',
  },
  {
    id: '7',
    source: 'SVT Fotboll',
    title: 'Regerande mästaren ångar på – Mjällby besegrar Öis i Svenska cupen',
    summary: 'Mjällby besegrade Öis och tar andra raka i Svenska cupen',
    time: '1 dag sedan',
    url: 'https://www.svt.se/sport/fotboll/regerande-mastaren-angar-pa-mjallby-besegrar-ois-i-svenska-cupen',
    color: '#ef4444',
  },
  {
    id: '8',
    source: 'Bollsvenskan',
    title: 'Klart: Degerfors säljer Philippe Ndinga till Philadelphia Union',
    summary: '20-åringen är klubbens största försäljning någonsin',
    time: '1 dag sedan',
    url: 'https://bollsvenskan.se',
    color: '#10b981',
  },
  {
    id: '9',
    source: 'Fotbolldirekt',
    title: 'Betygen: Daniel Svensson bäst i Dortmund',
    summary: 'Svensken strålar',
    time: '-10 min',
    url: 'https://fotbolldirekt.se/internationellt/betygen-daniel-svensson-bast-i-dortmund/',
    color: '#3b82f6',
  },
  {
    id: '10',
    source: 'SVT Fotboll',
    title: 'Rekordmannen pekas ut: "Ett bra vapen"',
    summary: 'Mohamed Soumah – Sirius nya vapen',
    time: '20 tim sedan',
    url: 'https://www.svt.se/sport/fotboll/rekordmannen-pekas-ut-ett-bra-vapen',
    color: '#ef4444',
  },
];

const SOURCES = [
  { value: '', label: 'Alla källor' },
  { value: 'Fotbolldirekt', label: 'Fotbolldirekt' },
  { value: 'Bollsvenskan', label: 'Bollsvenskan' },
  { value: 'SVT Fotboll', label: 'SVT Fotboll' },
];

export default function NyheterScreen() {
  const [selectedSource, setSelectedSource] = useState('');
  const [refreshing, setRefreshing] = useState(false);

  const filteredNews = selectedSource 
    ? NEWS_DATA.filter(news => news.source === selectedSource)
    : NEWS_DATA;

  const onRefresh = () => {
    setRefreshing(true);
    setTimeout(() => setRefreshing(false), 1000);
  };

  const openNews = (url: string) => {
    Linking.openURL(url);
  };

  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <ScrollView 
        style={styles.scrollView}
        showsVerticalScrollIndicator={false}
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={onRefresh}
            tintColor="#ffc107"
          />
        }
      >
        {/* Header */}
        <View style={styles.header}>
          <Text style={styles.headerLabel}>Live-uppdateringar</Text>
          <Text style={styles.headerTitle}>Fotbollsnyheter</Text>
          <Text style={styles.headerSubtitle}>
            Senaste nyheterna från svensk fotboll - Allsvenskan, Superettan och mer.
          </Text>
        </View>

        {/* Source Filter */}
        <View style={styles.filterContainer}>
          <ScrollView horizontal showsHorizontalScrollIndicator={false}>
            {SOURCES.map((source) => (
              <TouchableOpacity
                key={source.value}
                style={[
                  styles.filterChip,
                  selectedSource === source.value && styles.filterChipActive
                ]}
                onPress={() => setSelectedSource(source.value)}
              >
                <Text style={[
                  styles.filterChipText,
                  selectedSource === source.value && styles.filterChipTextActive
                ]}>
                  {source.label}
                </Text>
              </TouchableOpacity>
            ))}
          </ScrollView>
          
          <View style={styles.updateInfo}>
            <Ionicons name="time" size={14} color="#9ca3af" />
            <Text style={styles.updateText}>Uppdaterad: 11:30</Text>
          </View>
        </View>

        {/* News List */}
        <View style={styles.newsList}>
          {filteredNews.map((news) => (
            <TouchableOpacity 
              key={news.id} 
              style={styles.newsCard}
              onPress={() => openNews(news.url)}
            >
              <View style={styles.newsHeader}>
                <View style={[styles.sourceBadge, { backgroundColor: `${news.color}20` }]}>
                  <Text style={[styles.sourceText, { color: news.color }]}>
                    {news.source}
                  </Text>
                </View>
                <Text style={styles.newsTime}>{news.time}</Text>
              </View>
              
              <Text style={styles.newsTitle}>{news.title}</Text>
              <Text style={styles.newsSummary}>{news.summary}</Text>
              
              <View style={styles.readMore}>
                <Text style={styles.readMoreText}>Läs mer</Text>
                <Ionicons name="arrow-forward" size={14} color="#ffc107" />
              </View>
            </TouchableOpacity>
          ))}
        </View>

        {/* Blog Section */}
        <View style={styles.blogSection}>
          <View style={styles.sectionHeader}>
            <Text style={styles.sectionTitle}>Senaste från bloggen</Text>
            <TouchableOpacity>
              <Text style={styles.viewAllLink}>Alla inlägg</Text>
            </TouchableOpacity>
          </View>
          <Text style={styles.sectionSubtitle}>Nyheter och analyser</Text>
          
          <TouchableOpacity style={styles.blogCard}>
            <View style={styles.blogTag}>
              <Text style={styles.blogTagText}>Nyheter</Text>
            </View>
            <Text style={styles.blogDate}>2026-02-19</Text>
            <Text style={styles.blogTitle}>Välkommen till Fotbollsliv.com!</Text>
            <Text style={styles.blogExcerpt}>
              Vi lanserar Sveriges första super-maratontabell för herrfotboll.
            </Text>
          </TouchableOpacity>
        </View>

        {/* Footer Links */}
        <View style={styles.footerLinks}>
          <TouchableOpacity 
            style={styles.externalLink}
            onPress={() => Linking.openURL('https://fotbolldirekt.se')}
          >
            <Ionicons name="globe" size={18} color="#3b82f6" />
            <Text style={styles.externalLinkText}>Fotbolldirekt.se</Text>
          </TouchableOpacity>
          <TouchableOpacity 
            style={styles.externalLink}
            onPress={() => Linking.openURL('https://bollsvenskan.se')}
          >
            <Ionicons name="globe" size={18} color="#10b981" />
            <Text style={styles.externalLinkText}>Bollsvenskan.se</Text>
          </TouchableOpacity>
          <TouchableOpacity 
            style={styles.externalLink}
            onPress={() => Linking.openURL('https://www.svt.se/sport/fotboll')}
          >
            <Ionicons name="globe" size={18} color="#ef4444" />
            <Text style={styles.externalLinkText}>SVT Fotboll</Text>
          </TouchableOpacity>
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0a1628',
  },
  scrollView: {
    flex: 1,
  },
  header: {
    paddingHorizontal: 16,
    paddingTop: 16,
    paddingBottom: 20,
  },
  headerLabel: {
    color: '#ffc107',
    fontSize: 12,
    fontWeight: '600',
    marginBottom: 6,
  },
  headerTitle: {
    color: '#ffffff',
    fontSize: 28,
    fontWeight: 'bold',
    marginBottom: 8,
  },
  headerSubtitle: {
    color: '#9ca3af',
    fontSize: 14,
    lineHeight: 20,
  },
  filterContainer: {
    paddingHorizontal: 16,
    marginBottom: 20,
  },
  filterChip: {
    paddingHorizontal: 16,
    paddingVertical: 10,
    backgroundColor: '#0f172a',
    borderRadius: 20,
    marginRight: 10,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  filterChipActive: {
    backgroundColor: '#ffc107',
    borderColor: '#ffc107',
  },
  filterChipText: {
    color: '#ffffff',
    fontSize: 13,
    fontWeight: '500',
  },
  filterChipTextActive: {
    color: '#0a1628',
  },
  updateInfo: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    marginTop: 14,
  },
  updateText: {
    color: '#9ca3af',
    fontSize: 12,
  },
  newsList: {
    paddingHorizontal: 16,
  },
  newsCard: {
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 16,
    marginBottom: 12,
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
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 4,
  },
  sourceText: {
    fontSize: 11,
    fontWeight: '600',
  },
  newsTime: {
    color: '#6b7280',
    fontSize: 12,
  },
  newsTitle: {
    color: '#ffffff',
    fontSize: 16,
    fontWeight: '600',
    lineHeight: 22,
    marginBottom: 6,
  },
  newsSummary: {
    color: '#9ca3af',
    fontSize: 13,
    lineHeight: 18,
    marginBottom: 12,
  },
  readMore: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  readMoreText: {
    color: '#ffc107',
    fontSize: 13,
    fontWeight: '600',
  },
  blogSection: {
    paddingHorizontal: 16,
    paddingTop: 24,
    paddingBottom: 16,
  },
  sectionHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 4,
  },
  sectionTitle: {
    color: '#ffffff',
    fontSize: 18,
    fontWeight: 'bold',
  },
  viewAllLink: {
    color: '#ffc107',
    fontSize: 14,
    fontWeight: '600',
  },
  sectionSubtitle: {
    color: '#9ca3af',
    fontSize: 13,
    marginBottom: 16,
  },
  blogCard: {
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 16,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  blogTag: {
    backgroundColor: '#1e3a5f',
    alignSelf: 'flex-start',
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 4,
    marginBottom: 10,
  },
  blogTagText: {
    color: '#ffc107',
    fontSize: 11,
    fontWeight: '600',
  },
  blogDate: {
    color: '#6b7280',
    fontSize: 12,
    marginBottom: 6,
  },
  blogTitle: {
    color: '#ffffff',
    fontSize: 16,
    fontWeight: '600',
    marginBottom: 8,
  },
  blogExcerpt: {
    color: '#9ca3af',
    fontSize: 13,
    lineHeight: 18,
  },
  footerLinks: {
    flexDirection: 'row',
    justifyContent: 'center',
    flexWrap: 'wrap',
    gap: 12,
    paddingHorizontal: 16,
    paddingVertical: 24,
  },
  externalLink: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: '#0f172a',
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  externalLinkText: {
    color: '#ffffff',
    fontSize: 13,
  },
});
