import React, { useState, useCallback } from 'react';
import {
  View,
  Text,
  StyleSheet,
  FlatList,
  TouchableOpacity,
  ActivityIndicator,
  RefreshControl,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { useQuery } from '@tanstack/react-query';
import axios from 'axios';

const API_BASE = 'https://skytteliga-stats.preview.emergentagent.com/api';

interface TeamEntry {
  rank: number;
  display_rank: number;
  team_id: string;
  team_name: string;
  county: string;
  league_group: string;
  division: string;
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

const DIVISIONS = [
  { value: '', label: 'Alla divisioner' },
  { value: 'Allsvenskan', label: 'Allsvenskan' },
  { value: 'Superettan', label: 'Superettan' },
  { value: 'Division 1', label: 'Division 1' },
  { value: 'Division 2', label: 'Division 2' },
];

export default function MarathonScreen() {
  const [page, setPage] = useState(1);
  const [selectedDivision, setSelectedDivision] = useState('');
  const [showDivisionPicker, setShowDivisionPicker] = useState(false);

  const { data, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ['marathon-table', page, selectedDivision],
    queryFn: async () => {
      const params = new URLSearchParams({
        page: page.toString(),
        per_page: '25',
      });
      if (selectedDivision) {
        params.append('division', selectedDivision);
      }
      const response = await axios.get(`${API_BASE}/marathon-table?${params}`);
      return response.data;
    },
  });

  const onRefresh = useCallback(() => {
    setPage(1);
    refetch();
  }, [refetch]);

  const renderTeamItem = ({ item, index }: { item: TeamEntry; index: number }) => {
    const isTopThree = item.rank <= 3;
    
    return (
      <View style={[styles.teamCard, isTopThree && styles.topThreeCard]}>
        <View style={[styles.rankContainer, isTopThree && styles.topThreeRank]}>
          <Text style={[styles.rankNumber, isTopThree && styles.topThreeRankText]}>
            {item.display_rank || item.rank}
          </Text>
        </View>
        
        <View style={styles.teamInfo}>
          <Text style={styles.teamName} numberOfLines={1}>{item.team_name}</Text>
          <View style={styles.teamMeta}>
            <Text style={styles.divisionBadge}>{item.division}</Text>
            {item.league_group !== item.division && (
              <Text style={styles.leagueGroup}>{item.league_group}</Text>
            )}
          </View>
        </View>
        
        <View style={styles.statsGrid}>
          <View style={styles.statItem}>
            <Text style={styles.statValue}>{item.matches_played}</Text>
            <Text style={styles.statLabel}>S</Text>
          </View>
          <View style={styles.statItem}>
            <Text style={styles.statValue}>{item.wins}</Text>
            <Text style={styles.statLabel}>V</Text>
          </View>
          <View style={styles.statItem}>
            <Text style={styles.statValue}>{item.draws}</Text>
            <Text style={styles.statLabel}>O</Text>
          </View>
          <View style={styles.statItem}>
            <Text style={styles.statValue}>{item.losses}</Text>
            <Text style={styles.statLabel}>F</Text>
          </View>
          <View style={styles.goalDiffContainer}>
            <Text style={[
              styles.goalDiff,
              item.goal_difference > 0 ? styles.positive : 
              item.goal_difference < 0 ? styles.negative : styles.neutral
            ]}>
              {item.goal_difference > 0 ? '+' : ''}{item.goal_difference}
            </Text>
            <Text style={styles.statLabel}>MS</Text>
          </View>
          <View style={styles.pointsContainer}>
            <Text style={styles.weightedPoints}>{item.weighted_points.toFixed(1)}</Text>
            <Text style={styles.statLabel}>Viktat</Text>
          </View>
        </View>
      </View>
    );
  };

  const renderHeader = () => (
    <View style={styles.headerContainer}>
      <View style={styles.titleRow}>
        <Ionicons name="trophy" size={24} color="#ffc107" />
        <Text style={styles.screenTitle}>Maratontabellen</Text>
      </View>
      <Text style={styles.seasonSubtitle}>Säsong 2025</Text>
      
      {/* Division Filter */}
      <TouchableOpacity 
        style={styles.filterButton}
        onPress={() => setShowDivisionPicker(!showDivisionPicker)}
      >
        <Ionicons name="filter" size={18} color="#ffc107" />
        <Text style={styles.filterText}>
          {DIVISIONS.find(d => d.value === selectedDivision)?.label || 'Alla divisioner'}
        </Text>
        <Ionicons 
          name={showDivisionPicker ? "chevron-up" : "chevron-down"} 
          size={18} 
          color="#ffc107" 
        />
      </TouchableOpacity>
      
      {showDivisionPicker && (
        <View style={styles.divisionPicker}>
          {DIVISIONS.map((div) => (
            <TouchableOpacity
              key={div.value}
              style={[
                styles.divisionOption,
                selectedDivision === div.value && styles.selectedDivision
              ]}
              onPress={() => {
                setSelectedDivision(div.value);
                setPage(1);
                setShowDivisionPicker(false);
              }}
            >
              <Text style={[
                styles.divisionOptionText,
                selectedDivision === div.value && styles.selectedDivisionText
              ]}>
                {div.label}
              </Text>
            </TouchableOpacity>
          ))}
        </View>
      )}
      
      {/* Column Headers */}
      <View style={styles.columnHeaders}>
        <Text style={styles.columnHeaderText}>Lag</Text>
        <View style={styles.statsHeaderGrid}>
          <Text style={styles.headerStat}>S</Text>
          <Text style={styles.headerStat}>V</Text>
          <Text style={styles.headerStat}>O</Text>
          <Text style={styles.headerStat}>F</Text>
          <Text style={styles.headerStat}>MS</Text>
          <Text style={styles.headerStatWide}>Viktat</Text>
        </View>
      </View>
    </View>
  );

  const renderFooter = () => {
    if (!data) return null;
    
    return (
      <View style={styles.pagination}>
        <TouchableOpacity 
          style={[styles.pageButton, page === 1 && styles.pageButtonDisabled]}
          onPress={() => page > 1 && setPage(page - 1)}
          disabled={page === 1}
        >
          <Ionicons name="chevron-back" size={20} color={page === 1 ? '#4b5563' : '#ffc107'} />
        </TouchableOpacity>
        
        <Text style={styles.pageInfo}>
          Sida {data.page} av {data.total_pages}
        </Text>
        
        <TouchableOpacity 
          style={[styles.pageButton, page >= data.total_pages && styles.pageButtonDisabled]}
          onPress={() => page < data.total_pages && setPage(page + 1)}
          disabled={page >= data.total_pages}
        >
          <Ionicons name="chevron-forward" size={20} color={page >= data.total_pages ? '#4b5563' : '#ffc107'} />
        </TouchableOpacity>
      </View>
    );
  };

  if (isLoading && !data) {
    return (
      <SafeAreaView style={styles.container} edges={['top']}>
        <View style={styles.loadingContainer}>
          <ActivityIndicator size="large" color="#ffc107" />
          <Text style={styles.loadingText}>Laddar tabellen...</Text>
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <FlatList
        data={data?.entries || []}
        renderItem={renderTeamItem}
        keyExtractor={(item, index) => `${item.team_id}-${index}`}
        ListHeaderComponent={renderHeader}
        ListFooterComponent={renderFooter}
        contentContainerStyle={styles.listContent}
        showsVerticalScrollIndicator={false}
        refreshControl={
          <RefreshControl
            refreshing={isRefetching}
            onRefresh={onRefresh}
            tintColor="#ffc107"
            colors={['#ffc107']}
          />
        }
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0a1628',
  },
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
  },
  loadingText: {
    color: '#9ca3af',
    marginTop: 12,
    fontSize: 14,
  },
  listContent: {
    paddingHorizontal: 16,
    paddingBottom: 20,
  },
  headerContainer: {
    paddingTop: 16,
    paddingBottom: 12,
  },
  titleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  screenTitle: {
    fontSize: 24,
    fontWeight: 'bold',
    color: '#ffffff',
  },
  seasonSubtitle: {
    color: '#9ca3af',
    fontSize: 14,
    marginTop: 4,
    marginLeft: 34,
  },
  filterButton: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#1e3a5f',
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 8,
    marginTop: 16,
    gap: 8,
  },
  filterText: {
    color: '#ffffff',
    flex: 1,
    fontSize: 14,
  },
  divisionPicker: {
    backgroundColor: '#0f172a',
    borderRadius: 8,
    marginTop: 8,
    borderWidth: 1,
    borderColor: '#1e3a5f',
    overflow: 'hidden',
  },
  divisionOption: {
    paddingVertical: 12,
    paddingHorizontal: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#1e3a5f',
  },
  selectedDivision: {
    backgroundColor: '#1e3a5f',
  },
  divisionOptionText: {
    color: '#ffffff',
    fontSize: 14,
  },
  selectedDivisionText: {
    color: '#ffc107',
    fontWeight: '600',
  },
  columnHeaders: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: 12,
    paddingHorizontal: 8,
    marginTop: 16,
    backgroundColor: '#0f172a',
    borderRadius: 8,
  },
  columnHeaderText: {
    color: '#9ca3af',
    fontSize: 12,
    fontWeight: '600',
    flex: 1,
  },
  statsHeaderGrid: {
    flexDirection: 'row',
    gap: 8,
  },
  headerStat: {
    color: '#9ca3af',
    fontSize: 10,
    width: 24,
    textAlign: 'center',
  },
  headerStatWide: {
    color: '#9ca3af',
    fontSize: 10,
    width: 40,
    textAlign: 'center',
  },
  teamCard: {
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 12,
    marginTop: 8,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  topThreeCard: {
    borderColor: '#ffc107',
    borderWidth: 1,
  },
  rankContainer: {
    position: 'absolute',
    top: 12,
    left: 12,
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
  },
  topThreeRank: {
    backgroundColor: '#ffc107',
  },
  rankNumber: {
    color: '#ffc107',
    fontWeight: 'bold',
    fontSize: 12,
  },
  topThreeRankText: {
    color: '#0a1628',
  },
  teamInfo: {
    marginLeft: 40,
    marginBottom: 10,
  },
  teamName: {
    color: '#ffffff',
    fontWeight: '600',
    fontSize: 16,
  },
  teamMeta: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: 4,
    gap: 8,
  },
  divisionBadge: {
    color: '#ffc107',
    fontSize: 11,
    fontWeight: '500',
  },
  leagueGroup: {
    color: '#6b7280',
    fontSize: 11,
  },
  statsGrid: {
    flexDirection: 'row',
    justifyContent: 'flex-end',
    gap: 8,
  },
  statItem: {
    alignItems: 'center',
    width: 24,
  },
  statValue: {
    color: '#ffffff',
    fontWeight: '600',
    fontSize: 13,
  },
  statLabel: {
    color: '#6b7280',
    fontSize: 9,
    marginTop: 2,
  },
  goalDiffContainer: {
    alignItems: 'center',
    width: 32,
  },
  goalDiff: {
    fontWeight: '600',
    fontSize: 13,
  },
  positive: {
    color: '#10b981',
  },
  negative: {
    color: '#ef4444',
  },
  neutral: {
    color: '#9ca3af',
  },
  pointsContainer: {
    alignItems: 'center',
    width: 44,
  },
  weightedPoints: {
    color: '#ffc107',
    fontWeight: 'bold',
    fontSize: 14,
  },
  pagination: {
    flexDirection: 'row',
    justifyContent: 'center',
    alignItems: 'center',
    paddingVertical: 20,
    gap: 16,
  },
  pageButton: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
  },
  pageButtonDisabled: {
    backgroundColor: '#1e293b',
  },
  pageInfo: {
    color: '#9ca3af',
    fontSize: 14,
  },
});
