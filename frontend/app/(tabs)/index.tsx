import React, { useState, useCallback } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  ActivityIndicator,
  Linking,
  Modal,
  Image,
  RefreshControl,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { router } from 'expo-router';
import axios from 'axios';
import { API_BASE } from '../../lib/config';

const AVAILABLE_SEASONS = [2026, 2025, 2024, 2023, 2022, 2021, 2020];

interface TeamEntry {
  rank: number;
  team_name: string;
  division: string;
  league_group: string;
  points: number;
  weighted_points: number;
  goals_for: number;
  goals_against: number;
  goal_difference: number;
  wins: number;
  draws: number;
  losses: number;
  matches_played: number;
}

export default function HomeScreen() {
  const [selectedSeason, setSelectedSeason] = useState(2025);
  const [showSeasonPicker, setShowSeasonPicker] = useState(false);
  const queryClient = useQueryClient();
  const [refreshing, setRefreshing] = useState(false);

  const onRefresh = useCallback(async () => {
    setRefreshing(true);
    await queryClient.invalidateQueries({ queryKey: ['marathon-table'] });
    await queryClient.invalidateQueries({ queryKey: ['stats'] });
    await queryClient.invalidateQueries({ queryKey: ['ads'] });
    setRefreshing(false);
  }, [queryClient]);

  const { data: teamsData, isLoading: teamsLoading } = useQuery({
    queryKey: ['marathon-table', selectedSeason],
    queryFn: async () => {
      const response = await axios.get(`${API_BASE}/marathon-table?per_page=50&season=${selectedSeason}`);
      return response.data;
    },
  });

  const { data: statsData } = useQuery({
    queryKey: ['stats', selectedSeason],
    queryFn: async () => {
      const response = await axios.get(`${API_BASE}/stats?season=${selectedSeason}`);
      return response.data;
    },
  });

  const { data: adsData } = useQuery({
    queryKey: ['ads'],
    queryFn: async () => {
      const response = await axios.get(`${API_BASE}/ads`);
      return response.data;
    },
  });

  // Use dynamic stats from ALL teams (via /api/stats)
  const totalTeams = statsData?.total_teams || teamsData?.total || 0;
  const topTeam = statsData?.top_team || teamsData?.entries?.[0];
  const topGoalTeam = statsData?.most_goals_team;
  const bestDefense = statsData?.best_defense_team;
  const bestGoalDiffTeam = statsData?.best_goal_diff_team;

  // Format large numbers
  const formatNum = (n: number) => n?.toLocaleString('sv-SE') || '0';

  // Get a random team for "Veckans lag"
  const weeklyTeam = teamsData?.entries?.[Math.floor(Math.random() * Math.min(teamsData?.entries?.length || 1, 50))];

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
            colors={['#ffc107']}
          />
        }
      >
        {/* Season Selector + Refresh */}
        <View style={styles.topBar}>
          <TouchableOpacity 
            style={styles.seasonBadge}
            onPress={() => setShowSeasonPicker(true)}
          >
            <Text style={styles.seasonLabel}>Säsong</Text>
            <Text style={styles.seasonYear}>{selectedSeason}</Text>
            <Ionicons name="chevron-down" size={16} color="#ffc107" />
          </TouchableOpacity>
          <TouchableOpacity
            style={styles.refreshBtn}
            onPress={onRefresh}
            data-testid="refresh-data-btn"
          >
            <Ionicons name="refresh" size={18} color={refreshing ? '#10b981' : '#ffc107'} />
            <Text style={styles.refreshBtnText}>{refreshing ? 'Uppdaterar...' : 'Uppdatera'}</Text>
          </TouchableOpacity>
        </View>

        {/* Season Picker Modal */}
        <Modal
          visible={showSeasonPicker}
          transparent={true}
          animationType="fade"
          onRequestClose={() => setShowSeasonPicker(false)}
        >
          <TouchableOpacity 
            style={styles.modalOverlay}
            activeOpacity={1}
            onPress={() => setShowSeasonPicker(false)}
          >
            <View style={styles.seasonPickerModal}>
              <Text style={styles.seasonPickerTitle}>Välj säsong</Text>
              {AVAILABLE_SEASONS.map((season) => (
                <TouchableOpacity
                  key={season}
                  style={[
                    styles.seasonOption,
                    selectedSeason === season && styles.seasonOptionActive
                  ]}
                  onPress={() => {
                    setSelectedSeason(season);
                    setShowSeasonPicker(false);
                  }}
                >
                  <Text style={[
                    styles.seasonOptionText,
                    selectedSeason === season && styles.seasonOptionTextActive
                  ]}>
                    {season}
                  </Text>
                  {selectedSeason === season && (
                    <Ionicons name="checkmark" size={20} color="#ffc107" />
                  )}
                </TouchableOpacity>
              ))}
            </View>
          </TouchableOpacity>
        </Modal>

        {/* Hero Section */}
        <View style={styles.heroSection}>
          <Text style={styles.heroTitle}>Hela Sveriges{"\n"}fotbollsranking</Text>
          <Text style={styles.heroSubtitle}>
            Super-maratontabell för svensk herrfotboll. Hitta din klubb bland {totalTeams} lag — från Allsvenskan till Division 5.
          </Text>
          
          <View style={styles.heroButtons}>
            <TouchableOpacity 
              style={styles.primaryButton}
              onPress={() => router.push('/(tabs)/tabell')}
              data-testid="see-table-btn"
            >
              <Text style={styles.primaryButtonText}>Se hela tabellen</Text>
            </TouchableOpacity>
            <TouchableOpacity 
              style={styles.secondaryButton}
              onPress={() => router.push('/jamfor')}
              data-testid="compare-teams-btn"
            >
              <Ionicons name="swap-horizontal" size={16} color="#ffc107" />
              <Text style={styles.secondaryButtonText}>Jämför lag</Text>
            </TouchableOpacity>
          </View>
        </View>

        {/* Quick Stats Cards */}
        {teamsLoading ? (
          <ActivityIndicator size="large" color="#ffc107" style={styles.loader} />
        ) : (
          <>
            <View style={styles.statsCards}>
              <View style={styles.statCard}>
                <Text style={styles.statLabel}>Topplacerad</Text>
                <Text style={styles.statTeam}>{topTeam?.team_name || '-'}</Text>
                <Text style={styles.statValue}>{topTeam?.weighted_points?.toFixed(0) || '-'} VP</Text>
              </View>
              <View style={styles.statCard}>
                <Text style={styles.statLabel}>Flest mål</Text>
                <Text style={styles.statTeam}>{topGoalTeam?.team_name || '-'}</Text>
                <Text style={styles.statValue}>{topGoalTeam?.goals_for || '-'} mål</Text>
              </View>
              <View style={styles.statCard}>
                <Text style={styles.statLabel}>Bäst försvar</Text>
                <Text style={styles.statTeam}>{bestDefense?.team_name || '-'}</Text>
                <Text style={styles.statValue}>{bestDefense?.goals_against || '-'} insläppta</Text>
              </View>
            </View>

            {/* Veckans lag */}
            {weeklyTeam && (
              <View style={styles.weeklySection}>
                <Text style={styles.sectionTitle}>Veckans lag (Vecka 9)</Text>
                <View style={styles.weeklyCard}>
                  <View style={styles.weeklyTeamInfo}>
                    <View style={styles.teamInitials}>
                      <Text style={styles.initialsText}>
                        {weeklyTeam.team_name.substring(0, 3).toUpperCase()}
                      </Text>
                    </View>
                    <View>
                      <Text style={styles.weeklyTeamName}>{weeklyTeam.team_name}</Text>
                      <Text style={styles.weeklyDivision}>{weeklyTeam.division}</Text>
                    </View>
                  </View>
                  <Text style={styles.weeklyNote}>Slumpmässigt utvalt bland {totalTeams} lag</Text>
                  
                  <View style={styles.weeklyStats}>
                    <View style={styles.weeklyStatItem}>
                      <Text style={styles.weeklyStatValue}>{weeklyTeam.weighted_points?.toFixed(0)}</Text>
                      <Text style={styles.weeklyStatLabel}>Viktade poäng</Text>
                    </View>
                    <View style={styles.weeklyStatItem}>
                      <Text style={styles.weeklyStatValue}>{weeklyTeam.wins}</Text>
                      <Text style={styles.weeklyStatLabel}>Vinster</Text>
                    </View>
                    <View style={styles.weeklyStatItem}>
                      <Text style={styles.weeklyStatValue}>
                        {weeklyTeam.goal_difference > 0 ? '+' : ''}{weeklyTeam.goal_difference}
                      </Text>
                      <Text style={styles.weeklyStatLabel}>Målskillnad</Text>
                    </View>
                  </View>
                </View>
              </View>
            )}

            {/* Veckans höjdpunkter */}
            <View style={styles.highlightsSection}>
              <Text style={styles.sectionTitle}>Veckans höjdpunkter</Text>
              <View style={styles.highlightsGrid}>
                <TouchableOpacity style={styles.highlightCard}>
                  <Text style={styles.highlightLabel}>Bäst målskillnad</Text>
                  <Text style={styles.highlightTeam}>{bestGoalDiffTeam?.team_name || topTeam?.team_name}</Text>
                  <Text style={styles.highlightValue}>+{bestGoalDiffTeam?.goal_difference || topTeam?.goal_difference}</Text>
                  <Text style={styles.highlightDivision}>{bestGoalDiffTeam?.division || topTeam?.division}</Text>
                </TouchableOpacity>
                <TouchableOpacity style={styles.highlightCard}>
                  <Text style={styles.highlightLabel}>Flest gjorda mål</Text>
                  <Text style={styles.highlightTeam}>{topGoalTeam?.team_name}</Text>
                  <Text style={styles.highlightValue}>{topGoalTeam?.goals_for}</Text>
                  <Text style={styles.highlightDivision}>{topGoalTeam?.division}</Text>
                </TouchableOpacity>
                <TouchableOpacity style={styles.highlightCard}>
                  <Text style={styles.highlightLabel}>Starkast försvar</Text>
                  <Text style={styles.highlightTeam}>{bestDefense?.team_name}</Text>
                  <Text style={styles.highlightValue}>{bestDefense?.goals_against} insläppta</Text>
                  <Text style={styles.highlightDivision}>{bestDefense?.division}</Text>
                </TouchableOpacity>
              </View>
            </View>

            {/* News Preview */}
            {adsData?.ads?.length > 0 && (
              <View style={styles.adSection}>
                {adsData.ads.map((ad: any) => (
                  <TouchableOpacity
                    key={ad.id}
                    style={styles.adBanner}
                    onPress={() => Linking.openURL(ad.link_url)}
                    data-testid="ad-banner"
                  >
                    <Image
                      source={{ uri: ad.image_url }}
                      style={styles.adImage}
                      resizeMode="contain"
                    />
                    <View style={styles.adBadge}>
                      <Text style={styles.adBadgeText}>ANNONS</Text>
                    </View>
                  </TouchableOpacity>
                ))}
              </View>
            )}

            <View style={styles.newsSection}>
              <View style={styles.sectionHeader}>
                <Text style={styles.sectionTitle}>Senaste nyheterna</Text>
                <TouchableOpacity onPress={() => router.push('/(tabs)/nyheter')}>
                  <Text style={styles.viewAllLink}>Alla nyheter</Text>
                </TouchableOpacity>
              </View>
              <Text style={styles.newsSubtitle}>Live från svenska sportmedier</Text>
              
              <TouchableOpacity 
                style={styles.newsCard}
                onPress={() => Linking.openURL('https://fotbolldirekt.se')}
              >
                <Text style={styles.newsSource}>Fotbolldirekt</Text>
                <Text style={styles.newsTitle}>Landslagets bakslag: Stjärnan lämnar samlingen</Text>
                <Text style={styles.newsTime}>Ny</Text>
              </TouchableOpacity>
              
              <TouchableOpacity 
                style={styles.newsCard}
                onPress={() => Linking.openURL('https://www.svt.se/sport/fotboll')}
              >
                <Text style={styles.newsSource}>SVT Fotboll</Text>
                <Text style={styles.newsTitle}>Lamine Yamals nya succé: Drömmål och karriärens första hattrick</Text>
                <Text style={styles.newsTime}>13 tim sedan</Text>
              </TouchableOpacity>
            </View>

            {/* Overall Stats */}
            <View style={styles.overallStats}>
              <View style={styles.overallStatItem}>
                <Text style={styles.overallStatNumber}>{formatNum(totalTeams)}</Text>
                <Text style={styles.overallStatLabel}>Lag totalt</Text>
              </View>
              <View style={styles.overallStatItem}>
                <Text style={styles.overallStatNumber}>{statsData?.divisions || '-'}</Text>
                <Text style={styles.overallStatLabel}>Divisioner</Text>
              </View>
              <View style={styles.overallStatItem}>
                <Text style={styles.overallStatNumber}>{formatNum(statsData?.total_goals)}</Text>
                <Text style={styles.overallStatLabel}>Mål gjorda</Text>
              </View>
              <View style={styles.overallStatItem}>
                <Text style={styles.overallStatNumber}>{formatNum(statsData?.total_matches)}</Text>
                <Text style={styles.overallStatLabel}>Matcher</Text>
              </View>
            </View>

            {/* Top 10 Preview */}
            <View style={styles.topTenSection}>
              <View style={styles.sectionHeader}>
                <Text style={styles.sectionTitle}>Topp 10 i Sverige</Text>
                <TouchableOpacity onPress={() => router.push('/(tabs)/tabell')}>
                  <Text style={styles.viewAllLink}>Visa alla</Text>
                </TouchableOpacity>
              </View>
              <Text style={styles.topTenSubtitle}>Baserat på viktade poäng</Text>
              
              <View style={styles.tableHeader}>
                <Text style={styles.headerRank}>#</Text>
                <Text style={styles.headerTeam}>Lag</Text>
                <Text style={styles.headerStat}>S</Text>
                <Text style={styles.headerStat}>V</Text>
                <Text style={styles.headerStat}>O</Text>
                <Text style={styles.headerStat}>F</Text>
                <Text style={styles.headerStat}>+/-</Text>
                <Text style={styles.headerVP}>VP</Text>
              </View>
              
              {teamsData?.entries?.slice(0, 10).map((team: TeamEntry, index: number) => (
                <TouchableOpacity 
                  key={`${team.team_name}-${index}`} 
                  style={styles.tableRow}
                  onPress={() => router.push(`/team?name=${encodeURIComponent(team.team_name)}&season=${selectedSeason}`)}
                  data-testid={`top10-team-${index}`}
                >
                  <Text style={styles.rowRank}>{team.rank}</Text>
                  <View style={styles.rowTeamInfo}>
                    <Text style={styles.rowTeamName} numberOfLines={1}>{team.team_name}</Text>
                    <Text style={styles.rowDivision}>{team.division}</Text>
                  </View>
                  <Text style={styles.rowStat}>{team.matches_played}</Text>
                  <Text style={styles.rowStat}>{team.wins}</Text>
                  <Text style={styles.rowStat}>{team.draws || 0}</Text>
                  <Text style={styles.rowStat}>{team.losses || 0}</Text>
                  <Text style={[
                    styles.rowStat,
                    team.goal_difference > 0 ? styles.positive : 
                    team.goal_difference < 0 ? styles.negative : null
                  ]}>
                    {team.goal_difference > 0 ? '+' : ''}{team.goal_difference}
                  </Text>
                  <Text style={styles.rowVP}>{team.weighted_points.toFixed(0)}</Text>
                </TouchableOpacity>
              ))}
            </View>

            {/* Blog Preview */}
            <View style={styles.blogSection}>
              <View style={styles.sectionHeader}>
                <Text style={styles.sectionTitle}>Senaste från bloggen</Text>
                <TouchableOpacity>
                  <Text style={styles.viewAllLink}>Alla inlägg</Text>
                </TouchableOpacity>
              </View>
              <Text style={styles.blogSubtitle}>Nyheter och analyser</Text>
              
              <TouchableOpacity style={styles.blogCard}>
                <View style={styles.blogTag}>
                  <Text style={styles.blogTagText}>Nyheter</Text>
                </View>
                <Text style={styles.blogDate}>2026-02-19</Text>
                <Text style={styles.blogTitle}>Välkommen till Fotbollsliv.com!</Text>
              </TouchableOpacity>
            </View>

            {/* Divisions Overview */}
            <View style={styles.divisionsSection}>
              <Text style={styles.sectionTitle}>Lag per division</Text>
              <Text style={styles.divisionsSubtitle}>Alla divisioner i svensk herrfotboll</Text>
              
              <View style={styles.divisionsGrid}>
                {statsData?.division_counts ? (
                  Object.entries(statsData.division_counts as Record<string, number>)
                    .sort(([a], [b]) => {
                      const order = ['Allsvenskan', 'Superettan', 'Division 1', 'Division 2', 'Division 3', 'Division 4', 'Division 5', 'Division 6', 'Division 7'];
                      return order.indexOf(a) - order.indexOf(b);
                    })
                    .map(([div, count]) => (
                      <TouchableOpacity key={div} style={styles.divisionCard}>
                        <Text style={styles.divisionCount}>{count}</Text>
                        <Text style={styles.divisionName}>{div}</Text>
                      </TouchableOpacity>
                    ))
                ) : (
                  <ActivityIndicator size="small" color="#ffc107" />
                )}
              </View>
            </View>
          </>
        )}

        {/* Footer */}
        <View style={styles.footer}>
          <View style={styles.footerLogo}>
            <Ionicons name="football" size={24} color="#ffc107" />
            <Text style={styles.footerTitle}>Fotbollsliv.com</Text>
          </View>
          <Text style={styles.footerTagline}>Sveriges nationella super-maratontabell</Text>
          
          <View style={styles.footerLinks}>
            <TouchableOpacity onPress={() => router.push('/(tabs)/tabell')}>
              <Text style={styles.footerLink}>Tabell</Text>
            </TouchableOpacity>
            <TouchableOpacity onPress={() => router.push('/(tabs)/nyheter')}>
              <Text style={styles.footerLink}>Nyheter</Text>
            </TouchableOpacity>
            <TouchableOpacity onPress={() => router.push('/(tabs)/om')}>
              <Text style={styles.footerLink}>Om oss</Text>
            </TouchableOpacity>
            <TouchableOpacity onPress={() => router.push('/(tabs)/profil')}>
              <Text style={styles.footerLink}>Logga in</Text>
            </TouchableOpacity>
          </View>
          
          <Text style={styles.footerCopyright}>© 2025 Fotbollsliv.com. Alla rättigheter förbehållna.</Text>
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
  topBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingTop: 12,
  },
  seasonBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  refreshBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: '#1e293b',
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  refreshBtnText: {
    color: '#ffc107',
    fontSize: 12,
    fontWeight: '600',
  },
  seasonLabel: {
    color: '#9ca3af',
    fontSize: 12,
  },
  seasonYear: {
    color: '#ffc107',
    fontSize: 16,
    fontWeight: 'bold',
  },
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.7)',
    justifyContent: 'center',
    alignItems: 'center',
  },
  seasonPickerModal: {
    backgroundColor: '#0f172a',
    borderRadius: 16,
    padding: 20,
    width: '80%',
    maxWidth: 300,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  seasonPickerTitle: {
    color: '#ffffff',
    fontSize: 18,
    fontWeight: 'bold',
    marginBottom: 16,
    textAlign: 'center',
  },
  seasonOption: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: 14,
    paddingHorizontal: 16,
    borderRadius: 8,
    marginBottom: 8,
    backgroundColor: '#1e293b',
  },
  seasonOptionActive: {
    backgroundColor: '#1e3a5f',
    borderWidth: 1,
    borderColor: '#ffc107',
  },
  seasonOptionText: {
    color: '#ffffff',
    fontSize: 16,
  },
  seasonOptionTextActive: {
    color: '#ffc107',
    fontWeight: 'bold',
  },
  heroSection: {
    paddingHorizontal: 16,
    paddingVertical: 32,
  },
  heroTitle: {
    fontSize: 32,
    fontWeight: 'bold',
    color: '#ffffff',
    lineHeight: 40,
    marginBottom: 16,
  },
  heroSubtitle: {
    fontSize: 16,
    color: '#9ca3af',
    lineHeight: 24,
    marginBottom: 24,
  },
  heroButtons: {
    flexDirection: 'row',
    gap: 12,
  },
  primaryButton: {
    backgroundColor: '#ffc107',
    paddingHorizontal: 20,
    paddingVertical: 14,
    borderRadius: 8,
  },
  primaryButtonText: {
    color: '#0a1628',
    fontWeight: 'bold',
    fontSize: 14,
  },
  secondaryButton: {
    backgroundColor: 'transparent',
    paddingHorizontal: 20,
    paddingVertical: 14,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#ffc107',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  secondaryButtonText: {
    color: '#ffffff',
    fontWeight: '600',
    fontSize: 14,
  },
  loader: {
    padding: 40,
  },
  statsCards: {
    flexDirection: 'row',
    paddingHorizontal: 16,
    gap: 10,
    marginBottom: 24,
  },
  statCard: {
    flex: 1,
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 14,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  statLabel: {
    color: '#9ca3af',
    fontSize: 11,
    marginBottom: 6,
  },
  statTeam: {
    color: '#ffffff',
    fontSize: 13,
    fontWeight: '600',
    marginBottom: 4,
  },
  statValue: {
    color: '#ffc107',
    fontSize: 14,
    fontWeight: 'bold',
  },
  weeklySection: {
    paddingHorizontal: 16,
    marginBottom: 24,
  },
  sectionTitle: {
    color: '#ffffff',
    fontSize: 18,
    fontWeight: 'bold',
    marginBottom: 12,
  },
  weeklyCard: {
    backgroundColor: '#0f172a',
    borderRadius: 16,
    padding: 20,
    borderWidth: 1,
    borderColor: '#ffc107',
  },
  weeklyTeamInfo: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
    marginBottom: 12,
  },
  teamInitials: {
    width: 50,
    height: 50,
    borderRadius: 8,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
  },
  initialsText: {
    color: '#ffc107',
    fontWeight: 'bold',
    fontSize: 14,
  },
  weeklyTeamName: {
    color: '#ffffff',
    fontSize: 18,
    fontWeight: 'bold',
  },
  weeklyDivision: {
    color: '#9ca3af',
    fontSize: 13,
  },
  weeklyNote: {
    color: '#6b7280',
    fontSize: 12,
    marginBottom: 16,
  },
  weeklyStats: {
    flexDirection: 'row',
    justifyContent: 'space-around',
    borderTopWidth: 1,
    borderTopColor: '#1e3a5f',
    paddingTop: 16,
  },
  weeklyStatItem: {
    alignItems: 'center',
  },
  weeklyStatValue: {
    color: '#ffffff',
    fontSize: 24,
    fontWeight: 'bold',
  },
  weeklyStatLabel: {
    color: '#9ca3af',
    fontSize: 12,
    marginTop: 4,
  },
  highlightsSection: {
    paddingHorizontal: 16,
    marginBottom: 24,
  },
  highlightsGrid: {
    gap: 10,
  },
  highlightCard: {
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 16,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  highlightLabel: {
    color: '#9ca3af',
    fontSize: 12,
    marginBottom: 6,
  },
  highlightTeam: {
    color: '#ffffff',
    fontSize: 16,
    fontWeight: '600',
  },
  highlightValue: {
    color: '#10b981',
    fontSize: 20,
    fontWeight: 'bold',
    marginVertical: 4,
  },
  highlightDivision: {
    color: '#6b7280',
    fontSize: 12,
  },
  newsSection: {
    paddingHorizontal: 16,
    marginBottom: 24,
  },
  sectionHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 4,
  },
  viewAllLink: {
    color: '#ffc107',
    fontSize: 14,
    fontWeight: '600',
  },
  newsSubtitle: {
    color: '#9ca3af',
    fontSize: 13,
    marginBottom: 16,
  },
  newsCard: {
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 16,
    marginBottom: 10,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  newsSource: {
    color: '#3b82f6',
    fontSize: 12,
    fontWeight: '600',
    marginBottom: 6,
  },
  newsTitle: {
    color: '#ffffff',
    fontSize: 15,
    fontWeight: '600',
    marginBottom: 8,
    lineHeight: 22,
  },
  newsTime: {
    color: '#6b7280',
    fontSize: 12,
  },
  overallStats: {
    flexDirection: 'row',
    backgroundColor: '#0f172a',
    marginHorizontal: 16,
    borderRadius: 12,
    padding: 20,
    marginBottom: 24,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  overallStatItem: {
    flex: 1,
    alignItems: 'center',
  },
  overallStatNumber: {
    color: '#ffffff',
    fontSize: 22,
    fontWeight: 'bold',
  },
  overallStatLabel: {
    color: '#9ca3af',
    fontSize: 11,
    marginTop: 4,
  },
  topTenSection: {
    paddingHorizontal: 16,
    marginBottom: 24,
  },
  topTenSubtitle: {
    color: '#9ca3af',
    fontSize: 13,
    marginBottom: 16,
  },
  tableHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: 10,
    paddingHorizontal: 12,
    backgroundColor: '#0f172a',
    borderRadius: 8,
    marginBottom: 8,
  },
  headerRank: {
    color: '#9ca3af',
    fontSize: 12,
    width: 24,
  },
  headerTeam: {
    color: '#9ca3af',
    fontSize: 12,
    flex: 1,
  },
  headerStat: {
    color: '#9ca3af',
    fontSize: 10,
    width: 26,
    textAlign: 'center',
  },
  headerVP: {
    color: '#ffc107',
    fontSize: 10,
    fontWeight: '600',
    width: 32,
    textAlign: 'right',
  },
  tableRow: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: 12,
    paddingHorizontal: 12,
    backgroundColor: '#0f172a',
    borderRadius: 8,
    marginBottom: 6,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  rowRank: {
    color: '#ffc107',
    fontSize: 14,
    fontWeight: 'bold',
    width: 24,
  },
  rowTeamInfo: {
    flex: 1,
  },
  rowTeamName: {
    color: '#ffffff',
    fontSize: 13,
    fontWeight: '600',
  },
  rowDivision: {
    color: '#6b7280',
    fontSize: 10,
  },
  rowStat: {
    color: '#9ca3af',
    fontSize: 12,
    width: 26,
    textAlign: 'center',
  },
  rowVP: {
    color: '#ffc107',
    fontSize: 13,
    fontWeight: 'bold',
    width: 32,
    textAlign: 'right',
  },
  positive: {
    color: '#10b981',
  },
  negative: {
    color: '#ef4444',
  },
  blogSection: {
    paddingHorizontal: 16,
    marginBottom: 24,
  },
  blogSubtitle: {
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
  },
  divisionsSection: {
    paddingHorizontal: 16,
    marginBottom: 24,
  },
  divisionsSubtitle: {
    color: '#9ca3af',
    fontSize: 13,
    marginBottom: 16,
  },
  divisionsGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 10,
  },
  divisionCard: {
    width: '31%',
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 16,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  divisionCount: {
    color: '#ffc107',
    fontSize: 22,
    fontWeight: 'bold',
    marginBottom: 4,
  },
  divisionName: {
    color: '#9ca3af',
    fontSize: 11,
    textAlign: 'center',
  },
  footer: {
    backgroundColor: '#0f172a',
    padding: 24,
    alignItems: 'center',
    borderTopWidth: 1,
    borderTopColor: '#1e3a5f',
  },
  footerLogo: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    marginBottom: 8,
  },
  footerTitle: {
    color: '#ffffff',
    fontSize: 18,
    fontWeight: 'bold',
  },
  footerTagline: {
    color: '#9ca3af',
    fontSize: 13,
    marginBottom: 20,
  },
  footerLinks: {
    flexDirection: 'row',
    gap: 24,
    marginBottom: 20,
  },
  footerLink: {
    color: '#ffffff',
    fontSize: 14,
  },
  footerCopyright: {
    color: '#6b7280',
    fontSize: 11,
  },
  adSection: {
    paddingHorizontal: 16,
    marginBottom: 24,
    gap: 12,
  },
  adBanner: {
    borderRadius: 12,
    overflow: 'hidden',
    backgroundColor: '#fff',
    position: 'relative',
  },
  adImage: {
    width: '100%',
    height: 80,
  },
  adBadge: {
    position: 'absolute',
    top: 6,
    right: 6,
    backgroundColor: 'rgba(0,0,0,0.5)',
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: 4,
  },
  adBadgeText: {
    color: '#fff',
    fontSize: 8,
    fontWeight: '700',
    letterSpacing: 1,
  },
});
