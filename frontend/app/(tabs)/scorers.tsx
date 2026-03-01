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

interface PlayerEntry {
  rank: number;
  player_name: string;
  team_name: string;
  division: string;
  league_group: string;
  season: number;
  goals: number;
  matches: number;
  weighted_goals: number;
}

const DIVISIONS = [
  { value: '', label: 'Alla divisioner' },
  { value: 'Allsvenskan', label: 'Allsvenskan' },
  { value: 'Superettan', label: 'Superettan' },
  { value: 'Division 1', label: 'Division 1' },
  { value: 'Division 2', label: 'Division 2' },
  { value: 'Division 3', label: 'Division 3' },
];

export default function ScorersScreen() {
  const [selectedDivision, setSelectedDivision] = useState('');
  const [showDivisionPicker, setShowDivisionPicker] = useState(false);

  const { data, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ['top-scorers', selectedDivision],
    queryFn: async () => {
      const params = new URLSearchParams();
      if (selectedDivision) {
        params.append('division', selectedDivision);
      }
      const url = selectedDivision 
        ? `${API_BASE}/top-scorers?${params}` 
        : `${API_BASE}/top-scorers`;
      const response = await axios.get(url);
      return response.data;
    },
  });

  const onRefresh = useCallback(() => {
    refetch();
  }, [refetch]);

  const renderPlayerItem = ({ item, index }: { item: PlayerEntry; index: number }) => {
    const isTopThree = item.rank <= 3;
    const goalsPerMatch = item.matches > 0 ? (item.goals / item.matches).toFixed(2) : '0.00';
    
    return (
      <View style={[styles.playerCard, isTopThree && styles.topThreeCard]}>
        <View style={[styles.rankContainer, isTopThree && styles.topThreeRank]}>
          <Text style={[styles.rankNumber, isTopThree && styles.topThreeRankText]}>
            {item.rank}
          </Text>
        </View>
        
        <View style={styles.playerInfo}>
          <Text style={styles.playerName} numberOfLines={1}>{item.player_name}</Text>
          <View style={styles.playerMeta}>
            <Text style={styles.teamName} numberOfLines={1}>{item.team_name}</Text>
            <View style={styles.divisionTag}>
              <Text style={styles.divisionText}>{item.division}</Text>
            </View>
          </View>
        </View>
        
        <View style={styles.statsSection}>
          <View style={styles.mainStat}>
            <Text style={styles.goalsNumber}>{item.goals}</Text>
            <Text style={styles.goalsLabel}>Mål</Text>
          </View>
          <View style={styles.secondaryStats}>
            <View style={styles.statRow}>
              <Text style={styles.statText}>{item.matches} matcher</Text>
            </View>
            <View style={styles.statRow}>
              <Text style={styles.statText}>{goalsPerMatch} mål/match</Text>
            </View>
            <View style={styles.statRow}>
              <Text style={styles.weightedText}>{item.weighted_goals.toFixed(1)} viktat</Text>
            </View>
          </View>
        </View>
      </View>
    );
  };

  const renderHeader = () => (
    <View style={styles.headerContainer}>
      <View style={styles.titleRow}>
        <Ionicons name="football" size={24} color="#10b981" />
        <Text style={styles.screenTitle}>Skytteligan</Text>
      </View>
      <Text style={styles.seasonSubtitle}>Säsong 2025 - Topp 100 målskyttar</Text>
      
      {/* Division Filter */}
      <TouchableOpacity 
        style={styles.filterButton}
        onPress={() => setShowDivisionPicker(!showDivisionPicker)}
      >
        <Ionicons name="filter" size={18} color="#10b981" />
        <Text style={styles.filterText}>
          {DIVISIONS.find(d => d.value === selectedDivision)?.label || 'Alla divisioner'}
        </Text>
        <Ionicons 
          name={showDivisionPicker ? "chevron-up" : "chevron-down"} 
          size={18} 
          color="#10b981" 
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
      
      {/* Stats Summary */}
      <View style={styles.summaryContainer}>
        <View style={styles.summaryItem}>
          <Text style={styles.summaryValue}>{data?.total || '-'}</Text>
          <Text style={styles.summaryLabel}>Spelare</Text>
        </View>
        <View style={styles.summaryDivider} />
        <View style={styles.summaryItem}>
          <Text style={styles.summaryValue}>{data?.divisions?.length || '-'}</Text>
          <Text style={styles.summaryLabel}>Divisioner</Text>
        </View>
      </View>
    </View>
  );

  if (isLoading && !data) {
    return (
      <SafeAreaView style={styles.container} edges={['top']}>
        <View style={styles.loadingContainer}>
          <ActivityIndicator size="large" color="#10b981" />
          <Text style={styles.loadingText}>Laddar skytteligan...</Text>
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <FlatList
        data={data?.players?.slice(0, 100) || []}
        renderItem={renderPlayerItem}
        keyExtractor={(item, index) => `${item.player_name}-${item.team_name}-${index}`}
        ListHeaderComponent={renderHeader}
        contentContainerStyle={styles.listContent}
        showsVerticalScrollIndicator={false}
        refreshControl={
          <RefreshControl
            refreshing={isRefetching}
            onRefresh={onRefresh}
            tintColor="#10b981"
            colors={['#10b981']}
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
    backgroundColor: '#0f3d30',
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
    borderColor: '#0f3d30',
    overflow: 'hidden',
  },
  divisionOption: {
    paddingVertical: 12,
    paddingHorizontal: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#1e3a5f',
  },
  selectedDivision: {
    backgroundColor: '#0f3d30',
  },
  divisionOptionText: {
    color: '#ffffff',
    fontSize: 14,
  },
  selectedDivisionText: {
    color: '#10b981',
    fontWeight: '600',
  },
  summaryContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 16,
    marginTop: 16,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  summaryItem: {
    alignItems: 'center',
    flex: 1,
  },
  summaryValue: {
    color: '#ffffff',
    fontSize: 24,
    fontWeight: 'bold',
  },
  summaryLabel: {
    color: '#9ca3af',
    fontSize: 12,
    marginTop: 4,
  },
  summaryDivider: {
    width: 1,
    height: 40,
    backgroundColor: '#1e3a5f',
  },
  playerCard: {
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 14,
    marginTop: 10,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  topThreeCard: {
    borderColor: '#10b981',
  },
  rankContainer: {
    position: 'absolute',
    top: 14,
    left: 14,
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
  },
  topThreeRank: {
    backgroundColor: '#10b981',
  },
  rankNumber: {
    color: '#10b981',
    fontWeight: 'bold',
    fontSize: 13,
  },
  topThreeRankText: {
    color: '#0a1628',
  },
  playerInfo: {
    marginLeft: 48,
    marginBottom: 12,
  },
  playerName: {
    color: '#ffffff',
    fontWeight: 'bold',
    fontSize: 17,
  },
  playerMeta: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: 4,
    gap: 8,
    flexWrap: 'wrap',
  },
  teamName: {
    color: '#9ca3af',
    fontSize: 13,
    flex: 1,
  },
  divisionTag: {
    backgroundColor: '#1e3a5f',
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 4,
  },
  divisionText: {
    color: '#10b981',
    fontSize: 10,
    fontWeight: '600',
  },
  statsSection: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    borderTopWidth: 1,
    borderTopColor: '#1e3a5f',
    paddingTop: 12,
    marginTop: 4,
  },
  mainStat: {
    alignItems: 'center',
  },
  goalsNumber: {
    color: '#10b981',
    fontSize: 32,
    fontWeight: 'bold',
  },
  goalsLabel: {
    color: '#6b7280',
    fontSize: 12,
    marginTop: 2,
  },
  secondaryStats: {
    alignItems: 'flex-end',
    gap: 4,
  },
  statRow: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  statText: {
    color: '#9ca3af',
    fontSize: 13,
  },
  weightedText: {
    color: '#ffc107',
    fontSize: 13,
    fontWeight: '600',
  },
});
