import React from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  ActivityIndicator,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { useQuery } from '@tanstack/react-query';
import { router } from 'expo-router';
import axios from 'axios';

const API_BASE = 'https://skytteliga-stats.preview.emergentagent.com/api';

interface TeamEntry {
  rank: number;
  team_name: string;
  division: string;
  points: number;
  weighted_points: number;
  goals_for: number;
}

interface PlayerEntry {
  rank: number;
  player_name: string;
  team_name: string;
  division: string;
  goals: number;
  weighted_goals: number;
}

export default function HomeScreen() {
  const { data: teamsData, isLoading: teamsLoading } = useQuery({
    queryKey: ['marathon-preview'],
    queryFn: async () => {
      const response = await axios.get(`${API_BASE}/marathon-table?per_page=5`);
      return response.data;
    },
  });

  const { data: scorersData, isLoading: scorersLoading } = useQuery({
    queryKey: ['scorers-preview'],
    queryFn: async () => {
      const response = await axios.get(`${API_BASE}/top-scorers`);
      return response.data;
    },
  });

  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <ScrollView style={styles.scrollView} showsVerticalScrollIndicator={false}>
        {/* Header */}
        <View style={styles.header}>
          <View style={styles.logoContainer}>
            <Ionicons name="football" size={40} color="#ffc107" />
          </View>
          <Text style={styles.title}>Skytteliga Stats</Text>
          <Text style={styles.subtitle}>Svensk fotboll - Alla nivåer</Text>
        </View>

        {/* Season Badge */}
        <View style={styles.seasonBadge}>
          <Ionicons name="calendar" size={16} color="#ffc107" />
          <Text style={styles.seasonText}>Säsong 2025</Text>
        </View>

        {/* Top Teams Preview */}
        <View style={styles.section}>
          <View style={styles.sectionHeader}>
            <View style={styles.sectionTitleContainer}>
              <Ionicons name="trophy" size={20} color="#ffc107" />
              <Text style={styles.sectionTitle}>Maratontabellen</Text>
            </View>
            <TouchableOpacity
              style={styles.viewAllButton}
              onPress={() => router.push('/(tabs)/marathon')}
            >
              <Text style={styles.viewAllText}>Visa alla</Text>
              <Ionicons name="chevron-forward" size={16} color="#ffc107" />
            </TouchableOpacity>
          </View>

          {teamsLoading ? (
            <ActivityIndicator size="small" color="#ffc107" style={styles.loader} />
          ) : (
            <View style={styles.previewList}>
              {teamsData?.entries?.slice(0, 5).map((team: TeamEntry, index: number) => (
                <View key={`${team.team_name}-${index}`} style={styles.previewItem}>
                  <View style={styles.rankBadge}>
                    <Text style={styles.rankText}>{team.rank}</Text>
                  </View>
                  <View style={styles.itemInfo}>
                    <Text style={styles.itemName} numberOfLines={1}>{team.team_name}</Text>
                    <Text style={styles.itemSubtext}>{team.division}</Text>
                  </View>
                  <View style={styles.statsContainer}>
                    <Text style={styles.pointsValue}>{team.weighted_points.toFixed(1)}</Text>
                    <Text style={styles.pointsLabel}>poäng</Text>
                  </View>
                </View>
              ))}
            </View>
          )}
        </View>

        {/* Top Scorers Preview */}
        <View style={styles.section}>
          <View style={styles.sectionHeader}>
            <View style={styles.sectionTitleContainer}>
              <Ionicons name="football" size={20} color="#ffc107" />
              <Text style={styles.sectionTitle}>Skytteligan</Text>
            </View>
            <TouchableOpacity
              style={styles.viewAllButton}
              onPress={() => router.push('/(tabs)/scorers')}
            >
              <Text style={styles.viewAllText}>Visa alla</Text>
              <Ionicons name="chevron-forward" size={16} color="#ffc107" />
            </TouchableOpacity>
          </View>

          {scorersLoading ? (
            <ActivityIndicator size="small" color="#ffc107" style={styles.loader} />
          ) : (
            <View style={styles.previewList}>
              {scorersData?.players?.slice(0, 5).map((player: PlayerEntry, index: number) => (
                <View key={`${player.player_name}-${index}`} style={styles.previewItem}>
                  <View style={styles.rankBadge}>
                    <Text style={styles.rankText}>{player.rank}</Text>
                  </View>
                  <View style={styles.itemInfo}>
                    <Text style={styles.itemName} numberOfLines={1}>{player.player_name}</Text>
                    <Text style={styles.itemSubtext}>{player.team_name}</Text>
                  </View>
                  <View style={styles.statsContainer}>
                    <Text style={styles.goalsValue}>{player.goals}</Text>
                    <Text style={styles.goalsLabel}>mål</Text>
                  </View>
                </View>
              ))}
            </View>
          )}
        </View>

        {/* Stats Summary */}
        <View style={styles.statsSection}>
          <View style={styles.statCard}>
            <Ionicons name="people" size={24} color="#3b82f6" />
            <Text style={styles.statNumber}>{teamsData?.total || '-'}</Text>
            <Text style={styles.statLabel}>Lag</Text>
          </View>
          <View style={styles.statCard}>
            <Ionicons name="person" size={24} color="#10b981" />
            <Text style={styles.statNumber}>{scorersData?.total || '-'}</Text>
            <Text style={styles.statLabel}>Spelare</Text>
          </View>
          <View style={styles.statCard}>
            <Ionicons name="layers" size={24} color="#f59e0b" />
            <Text style={styles.statNumber}>{scorersData?.divisions?.length || '-'}</Text>
            <Text style={styles.statLabel}>Divisioner</Text>
          </View>
        </View>

        <View style={styles.footer}>
          <Text style={styles.footerText}>Data från Svensk Fotboll</Text>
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
    alignItems: 'center',
    paddingVertical: 24,
    paddingHorizontal: 16,
  },
  logoContainer: {
    width: 72,
    height: 72,
    borderRadius: 36,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 12,
  },
  title: {
    fontSize: 28,
    fontWeight: 'bold',
    color: '#ffffff',
    marginBottom: 4,
  },
  subtitle: {
    fontSize: 14,
    color: '#9ca3af',
  },
  seasonBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'center',
    backgroundColor: '#1e3a5f',
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 20,
    marginBottom: 20,
    gap: 8,
  },
  seasonText: {
    color: '#ffc107',
    fontWeight: '600',
    fontSize: 14,
  },
  section: {
    marginHorizontal: 16,
    marginBottom: 20,
    backgroundColor: '#0f172a',
    borderRadius: 16,
    padding: 16,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  sectionHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 16,
  },
  sectionTitleContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  sectionTitle: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#ffffff',
  },
  viewAllButton: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  viewAllText: {
    color: '#ffc107',
    fontSize: 14,
    fontWeight: '600',
  },
  loader: {
    padding: 20,
  },
  previewList: {
    gap: 10,
  },
  previewItem: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#1e293b',
    padding: 12,
    borderRadius: 12,
    gap: 12,
  },
  rankBadge: {
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
  },
  rankText: {
    color: '#ffc107',
    fontWeight: 'bold',
    fontSize: 14,
  },
  itemInfo: {
    flex: 1,
  },
  itemName: {
    color: '#ffffff',
    fontWeight: '600',
    fontSize: 15,
  },
  itemSubtext: {
    color: '#9ca3af',
    fontSize: 12,
    marginTop: 2,
  },
  statsContainer: {
    alignItems: 'flex-end',
  },
  pointsValue: {
    color: '#ffc107',
    fontWeight: 'bold',
    fontSize: 16,
  },
  pointsLabel: {
    color: '#6b7280',
    fontSize: 11,
  },
  goalsValue: {
    color: '#10b981',
    fontWeight: 'bold',
    fontSize: 16,
  },
  goalsLabel: {
    color: '#6b7280',
    fontSize: 11,
  },
  statsSection: {
    flexDirection: 'row',
    justifyContent: 'space-around',
    marginHorizontal: 16,
    marginBottom: 20,
    gap: 12,
  },
  statCard: {
    flex: 1,
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 16,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  statNumber: {
    color: '#ffffff',
    fontSize: 20,
    fontWeight: 'bold',
    marginTop: 8,
  },
  statLabel: {
    color: '#9ca3af',
    fontSize: 12,
    marginTop: 2,
  },
  footer: {
    alignItems: 'center',
    paddingVertical: 20,
  },
  footerText: {
    color: '#6b7280',
    fontSize: 12,
  },
});
