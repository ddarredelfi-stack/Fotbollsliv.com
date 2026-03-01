import React, { useState } from 'react';
import { View, Text, StyleSheet, ScrollView, TouchableOpacity, ActivityIndicator } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { useQuery } from '@tanstack/react-query';
import { router, useLocalSearchParams } from 'expo-router';
import axios from 'axios';
import { API_BASE } from '../lib/config';
import { useAuth } from '../lib/auth';

interface TeamData {
  rank: number;
  team_id: string;
  team_name: string;
  team_short: string;
  division: string;
  county: string;
  league_group: string;
  matches_played: number;
  wins: number;
  draws: number;
  losses: number;
  goals_for: number;
  goals_against: number;
  goal_difference: number;
  points: number;
  weighted_points: number;
}

function StatCard({ label, value, color }: { label: string; value: string | number; color?: string }) {
  return (
    <View style={styles.statCard}>
      <Text style={styles.statCardLabel}>{label}</Text>
      <Text style={[styles.statCardValue, color ? { color } : null]}>{value}</Text>
    </View>
  );
}

export default function TeamScreen() {
  const { name, season = '2025' } = useLocalSearchParams<{ name: string; season?: string }>();
  const { user, followTeam, unfollowTeam, isFollowing } = useAuth();
  const [followLoading, setFollowLoading] = useState(false);

  const { data: team, isLoading, error } = useQuery({
    queryKey: ['team-detail', name, season],
    queryFn: async () => {
      // Fetch all teams in pages of 200
      const firstPage = await axios.get(`${API_BASE}/marathon-table?season=${season}&per_page=200&page=1`);
      let entries = firstPage.data.entries || [];
      const total = firstPage.data.total || 0;
      
      // If more pages needed
      if (total > 200) {
        const page2 = await axios.get(`${API_BASE}/marathon-table?season=${season}&per_page=200&page=2`);
        entries = [...entries, ...(page2.data.entries || [])];
      }
      if (total > 400) {
        const page3 = await axios.get(`${API_BASE}/marathon-table?season=${season}&per_page=200&page=3`);
        entries = [...entries, ...(page3.data.entries || [])];
      }
      if (total > 600) {
        const page4 = await axios.get(`${API_BASE}/marathon-table?season=${season}&per_page=200&page=4`);
        entries = [...entries, ...(page4.data.entries || [])];
      }

      const searchName = (name || '').normalize('NFC').toLowerCase();
      const found = entries.find((e: TeamData) => 
        e.team_name.normalize('NFC').toLowerCase() === searchName
      );
      if (!found) throw new Error('Lag hittades inte');
      return found as TeamData;
    },
    enabled: !!name,
  });

  const winRate = team && team.matches_played > 0
    ? ((team.wins / team.matches_played) * 100).toFixed(0)
    : '0';

  const divisionMultiplier: Record<string, number> = {
    'Allsvenskan': 3.0, 'Superettan': 2.5, 'Division 1': 2.0,
    'Division 2': 1.6, 'Division 3': 1.2, 'Division 4': 1.0,
  };

  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <ScrollView style={styles.scrollView} showsVerticalScrollIndicator={false}>
        {/* Header */}
        <View style={styles.header}>
          <TouchableOpacity style={styles.backButton} onPress={() => router.back()} data-testid="team-back-btn">
            <Ionicons name="arrow-back" size={22} color="#fff" />
          </TouchableOpacity>
          <View style={{ flex: 1 }}>
            <Text style={styles.headerTitle} numberOfLines={1}>Lagdetaljer</Text>
            <Text style={styles.headerSub}>Säsong {season}</Text>
          </View>
          <TouchableOpacity
            style={styles.compareBtn}
            onPress={() => router.push(`/jamfor?preselect=${encodeURIComponent(name || '')}`)}
            data-testid="team-compare-btn"
          >
            <Ionicons name="swap-horizontal" size={16} color="#ffc107" />
          </TouchableOpacity>
        </View>

        {isLoading && <ActivityIndicator size="large" color="#ffc107" style={{ marginTop: 60 }} />}

        {error && (
          <View style={styles.errorCard}>
            <Ionicons name="alert-circle" size={24} color="#ef4444" />
            <Text style={styles.errorText}>Laget "{name}" hittades inte</Text>
          </View>
        )}

        {team && (
          <>
            {/* Team Hero */}
            <View style={styles.heroCard}>
              <View style={styles.badge}>
                <Text style={styles.badgeText}>{team.team_short}</Text>
              </View>
              <Text style={styles.teamName}>{team.team_name}</Text>
              <View style={styles.metaRow}>
                <View style={styles.metaChip}>
                  <Ionicons name="trophy-outline" size={12} color="#ffc107" />
                  <Text style={styles.metaText}>{team.division}</Text>
                </View>
                <View style={styles.metaChip}>
                  <Ionicons name="location-outline" size={12} color="#3b82f6" />
                  <Text style={styles.metaText}>{team.county}</Text>
                </View>
                {team.league_group && team.league_group !== team.division && (
                  <View style={styles.metaChip}>
                    <Ionicons name="people-outline" size={12} color="#10b981" />
                    <Text style={styles.metaText}>{team.league_group}</Text>
                  </View>
                )}
              </View>
            </View>

            {/* Follow Team Button */}
            {user && team.team_id && (
              <TouchableOpacity
                style={[
                  styles.followBtn,
                  isFollowing(team.team_id) && styles.followBtnActive,
                  followLoading && { opacity: 0.6 },
                ]}
                disabled={followLoading}
                onPress={async () => {
                  setFollowLoading(true);
                  try {
                    if (isFollowing(team.team_id)) {
                      await unfollowTeam(team.team_id);
                    } else {
                      await followTeam(team.team_id);
                    }
                  } catch {} finally { setFollowLoading(false); }
                }}
                data-testid="follow-team-btn"
              >
                <Ionicons
                  name={isFollowing(team.team_id) ? 'heart' : 'heart-outline'}
                  size={18}
                  color={isFollowing(team.team_id) ? '#ef4444' : '#ffc107'}
                />
                <Text style={[styles.followBtnText, isFollowing(team.team_id) && styles.followBtnTextActive]}>
                  {followLoading ? 'Laddar...' : isFollowing(team.team_id) ? 'Slutar följa' : 'Följ lag'}
                </Text>
              </TouchableOpacity>
            )}
            {!user && (
              <TouchableOpacity
                style={styles.loginPromptBtn}
                onPress={() => router.push('/login')}
                data-testid="login-to-follow-btn"
              >
                <Ionicons name="heart-outline" size={16} color="#6b7280" />
                <Text style={styles.loginPromptText}>Logga in för att följa laget</Text>
              </TouchableOpacity>
            )}

            {/* Key Stats */}
            <View style={styles.keyStatsRow}>
              <View style={styles.keyStat}>
                <Text style={styles.keyStatValue}>#{team.rank}</Text>
                <Text style={styles.keyStatLabel}>Ranking</Text>
              </View>
              <View style={styles.keyStatDivider} />
              <View style={styles.keyStat}>
                <Text style={[styles.keyStatValue, { color: '#ffc107' }]}>{team.weighted_points}</Text>
                <Text style={styles.keyStatLabel}>Viktade poäng</Text>
              </View>
              <View style={styles.keyStatDivider} />
              <View style={styles.keyStat}>
                <Text style={styles.keyStatValue}>{winRate}%</Text>
                <Text style={styles.keyStatLabel}>Vinstprocent</Text>
              </View>
            </View>

            {/* Match Results */}
            <View style={styles.section}>
              <Text style={styles.sectionTitle}>Matcher</Text>
              <View style={styles.statsGrid}>
                <StatCard label="Spelade" value={team.matches_played} />
                <StatCard label="Vinster" value={team.wins} color="#10b981" />
                <StatCard label="Oavgjort" value={team.draws} color="#f59e0b" />
                <StatCard label="Förluster" value={team.losses} color="#ef4444" />
              </View>

              {/* Win/Draw/Loss bar */}
              {team.matches_played > 0 && (
                <View style={styles.resultBar}>
                  <View style={[styles.barWin, { flex: team.wins || 0.1 }]} />
                  <View style={[styles.barDraw, { flex: team.draws || 0.1 }]} />
                  <View style={[styles.barLoss, { flex: team.losses || 0.1 }]} />
                </View>
              )}
              <View style={styles.resultLabels}>
                <Text style={[styles.resultLabel, { color: '#10b981' }]}>V {team.wins}</Text>
                <Text style={[styles.resultLabel, { color: '#f59e0b' }]}>O {team.draws}</Text>
                <Text style={[styles.resultLabel, { color: '#ef4444' }]}>F {team.losses}</Text>
              </View>
            </View>

            {/* Goals */}
            <View style={styles.section}>
              <Text style={styles.sectionTitle}>Mål</Text>
              <View style={styles.statsGrid}>
                <StatCard label="Gjorda mål" value={team.goals_for} color="#10b981" />
                <StatCard label="Insläppta" value={team.goals_against} color="#ef4444" />
                <StatCard label="Målskillnad" value={team.goal_difference > 0 ? `+${team.goal_difference}` : team.goal_difference} color={team.goal_difference > 0 ? '#10b981' : team.goal_difference < 0 ? '#ef4444' : '#9ca3af'} />
                <StatCard label="Mål/match" value={team.matches_played > 0 ? (team.goals_for / team.matches_played).toFixed(1) : '0'} />
              </View>
            </View>

            {/* Points */}
            <View style={styles.section}>
              <Text style={styles.sectionTitle}>Poäng</Text>
              <View style={styles.statsGrid}>
                <StatCard label="Tabellpoäng" value={team.points} />
                <StatCard label="Viktade poäng" value={team.weighted_points} color="#ffc107" />
                <StatCard label="Multiplikator" value={`${divisionMultiplier[team.division] || 1.0}x`} />
                <StatCard label="Poäng/match" value={team.matches_played > 0 ? (team.points / team.matches_played).toFixed(1) : '0'} />
              </View>
            </View>
          </>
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
    paddingBottom: 12,
    gap: 14,
  },
  backButton: {
    width: 40, height: 40, borderRadius: 10,
    backgroundColor: '#1e3a5f', alignItems: 'center', justifyContent: 'center',
  },
  headerTitle: { color: '#fff', fontSize: 20, fontWeight: 'bold' },
  headerSub: { color: '#9ca3af', fontSize: 12 },
  compareBtn: {
    width: 40, height: 40, borderRadius: 10,
    backgroundColor: '#1e3a5f', alignItems: 'center', justifyContent: 'center',
  },
  errorCard: {
    flexDirection: 'row', alignItems: 'center', gap: 10,
    backgroundColor: '#1e293b', margin: 16, padding: 16, borderRadius: 12,
  },
  errorText: { color: '#ef4444', fontSize: 14 },
  heroCard: {
    alignItems: 'center', paddingVertical: 24, paddingHorizontal: 16,
  },
  badge: {
    width: 64, height: 64, borderRadius: 16,
    backgroundColor: '#1e3a5f', alignItems: 'center', justifyContent: 'center',
    marginBottom: 14,
  },
  badgeText: { color: '#ffc107', fontWeight: 'bold', fontSize: 18 },
  teamName: { color: '#fff', fontSize: 22, fontWeight: 'bold', marginBottom: 10, textAlign: 'center' },
  metaRow: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: 8 },
  metaChip: {
    flexDirection: 'row', alignItems: 'center', gap: 4,
    backgroundColor: '#0f172a', paddingHorizontal: 10, paddingVertical: 5, borderRadius: 8,
    borderWidth: 1, borderColor: '#1e3a5f',
  },
  metaText: { color: '#d1d5db', fontSize: 12 },
  keyStatsRow: {
    flexDirection: 'row', alignItems: 'center',
    marginHorizontal: 16, marginBottom: 20,
    backgroundColor: '#0f172a', borderRadius: 14, padding: 18,
    borderWidth: 1, borderColor: '#1e3a5f',
  },
  keyStat: { flex: 1, alignItems: 'center' },
  keyStatValue: { color: '#fff', fontSize: 22, fontWeight: 'bold' },
  keyStatLabel: { color: '#9ca3af', fontSize: 11, marginTop: 4 },
  keyStatDivider: { width: 1, height: 36, backgroundColor: '#1e3a5f' },
  section: {
    marginHorizontal: 16, marginBottom: 20,
    backgroundColor: '#0f172a', borderRadius: 14, padding: 18,
    borderWidth: 1, borderColor: '#1e3a5f',
  },
  sectionTitle: {
    color: '#9ca3af', fontSize: 11, fontWeight: '600',
    textTransform: 'uppercase', letterSpacing: 1, marginBottom: 14,
  },
  statsGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
  statCard: {
    backgroundColor: '#1e293b', borderRadius: 10, padding: 14,
    width: '47%', flexGrow: 1,
  },
  statCardLabel: { color: '#9ca3af', fontSize: 11, marginBottom: 4 },
  statCardValue: { color: '#fff', fontSize: 20, fontWeight: 'bold' },
  resultBar: {
    flexDirection: 'row', height: 8, borderRadius: 4,
    overflow: 'hidden', marginTop: 14,
  },
  barWin: { backgroundColor: '#10b981' },
  barDraw: { backgroundColor: '#f59e0b' },
  barLoss: { backgroundColor: '#ef4444' },
  resultLabels: {
    flexDirection: 'row', justifyContent: 'space-between', marginTop: 6,
  },
  resultLabel: { fontSize: 12, fontWeight: '600' },
  followBtn: {
    flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8,
    marginHorizontal: 16, marginBottom: 16, paddingVertical: 14, borderRadius: 12,
    backgroundColor: '#1e293b', borderWidth: 1, borderColor: '#1e3a5f',
  },
  followBtnActive: { backgroundColor: '#1f1215', borderColor: '#7f1d1d' },
  followBtnText: { color: '#ffc107', fontSize: 14, fontWeight: '600' },
  followBtnTextActive: { color: '#ef4444' },
  loginPromptBtn: {
    flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6,
    marginHorizontal: 16, marginBottom: 16, paddingVertical: 10,
  },
  loginPromptText: { color: '#6b7280', fontSize: 13 },
});
