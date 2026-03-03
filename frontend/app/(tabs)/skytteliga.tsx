import React, { useState, useCallback, useMemo } from 'react';
import {
  View,
  Text,
  StyleSheet,
  FlatList,
  TouchableOpacity,
  ActivityIndicator,
  RefreshControl,
  Modal,
  TextInput,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { useQuery } from '@tanstack/react-query';
import axios from 'axios';
import { API_BASE } from '../../lib/config';

const AVAILABLE_SEASONS = [2026, 2025, 2024, 2023, 2022, 2021, 2020];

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
  { value: 'Division 4', label: 'Division 4' },
  { value: 'Division 5', label: 'Division 5' },
];

export default function SkytteligaScreen() {
  const [selectedDivision, setSelectedDivision] = useState('');
  const [selectedSeason, setSelectedSeason] = useState(2026);
  const [showDivisionPicker, setShowDivisionPicker] = useState(false);
  const [showSeasonPicker, setShowSeasonPicker] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');

  const { data, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ['top-scorers', selectedDivision, selectedSeason],
    queryFn: async () => {
      const params = new URLSearchParams();
      params.append('season', selectedSeason.toString());
      if (selectedDivision) {
        params.append('division', selectedDivision);
      }
      const response = await axios.get(`${API_BASE}/top-scorers?${params}`);
      return response.data;
    },
  });

  const filteredPlayers = useMemo(() => {
    const players = data?.players || [];
    if (!searchQuery.trim()) return players;
    const q = searchQuery.toLowerCase();
    return players.filter((p: PlayerEntry) =>
      p.player_name.toLowerCase().includes(q) ||
      p.team_name.toLowerCase().includes(q)
    );
  }, [data?.players, searchQuery]);

  const onRefresh = useCallback(() => {
    refetch();
  }, [refetch]);

  const renderPlayerItem = ({ item, index }: { item: PlayerEntry; index: number }) => {
    const isTopThree = item.rank <= 3;
    const goalsPerMatch = item.matches > 0 ? (item.goals / item.matches).toFixed(2) : '0.00';
    
    return (
      <View style={[styles.playerCard, isTopThree && styles.topThreeCard]}>
        <View style={styles.playerRow}>
          <View style={[styles.rankContainer, isTopThree && styles.topThreeRank]}>
            <Text style={[styles.rankNumber, isTopThree && styles.topThreeRankText]}>
              {item.rank}
            </Text>
          </View>
          
          <View style={styles.playerInfo}>
            <Text style={styles.playerName} numberOfLines={1}>{item.player_name}</Text>
            <Text style={styles.teamName} numberOfLines={1}>{item.team_name}</Text>
            <View style={styles.divisionTag}>
              <Text style={styles.divisionText}>{item.division}</Text>
            </View>
          </View>
          
          <View style={styles.goalsContainer}>
            <Text style={styles.goalsNumber}>{item.goals}</Text>
            <Text style={styles.goalsLabel}>mål</Text>
          </View>
        </View>
        
        <View style={styles.statsRow}>
          <View style={styles.statItem}>
            <Text style={styles.statValue}>{item.matches}</Text>
            <Text style={styles.statLabel}>Matcher</Text>
          </View>
          <View style={styles.statItem}>
            <Text style={styles.statValue}>{goalsPerMatch}</Text>
            <Text style={styles.statLabel}>Mål/match</Text>
          </View>
          <View style={styles.statItem}>
            <Text style={[styles.statValue, styles.weightedValue]}>{item.weighted_goals.toFixed(1)}</Text>
            <Text style={styles.statLabel}>Viktade mål</Text>
          </View>
        </View>
      </View>
    );
  };

  const renderHeader = () => (
    <View style={styles.headerContainer}>
      <Text style={styles.screenTitle}>Skytteligan</Text>
      
      {/* Season Selector */}
      <TouchableOpacity 
        style={styles.seasonSelector}
        onPress={() => setShowSeasonPicker(true)}
      >
        <Ionicons name="calendar" size={16} color="#ffc107" />
        <Text style={styles.seasonText}>Säsong {selectedSeason}</Text>
        <Ionicons name="chevron-down" size={16} color="#ffc107" />
      </TouchableOpacity>
      
      <Text style={styles.screenSubtitle}>{data?.computed_stats?.total_scorers || data?.total || 0} målskyttar</Text>
      
      {/* Search Bar */}
      <View style={styles.searchContainer}>
        <Ionicons name="search" size={18} color="#6b7280" />
        <TextInput
          style={styles.searchInput}
          placeholder="Sök spelare eller lag..."
          placeholderTextColor="#6b7280"
          value={searchQuery}
          onChangeText={setSearchQuery}
          data-testid="search-player-input"
        />
        {searchQuery.length > 0 && (
          <TouchableOpacity onPress={() => setSearchQuery('')} data-testid="clear-search-btn">
            <Ionicons name="close-circle" size={20} color="#6b7280" />
          </TouchableOpacity>
        )}
      </View>
      {searchQuery.trim().length > 0 && (
        <Text style={styles.searchResultText}>{filteredPlayers.length} träffar för "{searchQuery}"</Text>
      )}
      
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
          <View style={styles.pickerModal}>
            <Text style={styles.pickerTitle}>Välj säsong</Text>
            {AVAILABLE_SEASONS.map((season) => (
              <TouchableOpacity
                key={season}
                style={[
                  styles.pickerOption,
                  selectedSeason === season && styles.pickerOptionActive
                ]}
                onPress={() => {
                  setSelectedSeason(season);
                  setShowSeasonPicker(false);
                }}
              >
                <Text style={[
                  styles.pickerOptionText,
                  selectedSeason === season && styles.pickerOptionTextActive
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
          <Text style={styles.summaryValue}>{data?.computed_stats?.total_scorers || data?.players?.length || '-'}</Text>
          <Text style={styles.summaryLabel}>Skyttar</Text>
        </View>
        <View style={styles.summaryDivider} />
        <View style={styles.summaryItem}>
          <Text style={styles.summaryValue}>{data?.computed_stats?.total_goals?.toLocaleString('sv-SE') || '-'}</Text>
          <Text style={styles.summaryLabel}>Totala mål</Text>
        </View>
        <View style={styles.summaryDivider} />
        <View style={styles.summaryItem}>
          <Text style={styles.summaryValue}>{data?.computed_stats?.divisions || '-'}</Text>
          <Text style={styles.summaryLabel}>Divisioner</Text>
        </View>
        <View style={styles.summaryDivider} />
        <View style={styles.summaryItem}>
          <Text style={styles.summaryValue}>{data?.computed_stats?.unique_teams || '-'}</Text>
          <Text style={styles.summaryLabel}>Unika lag</Text>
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
        data={filteredPlayers.slice(0, 100)}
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
        ListEmptyComponent={
          searchQuery.trim() ? (
            <View style={styles.emptyContainer}>
              <Ionicons name="search-outline" size={48} color="#4b5563" />
              <Text style={styles.emptyText}>Inga spelare hittades för "{searchQuery}"</Text>
            </View>
          ) : null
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
  screenTitle: {
    fontSize: 24,
    fontWeight: 'bold',
    color: '#ffffff',
  },
  seasonSelector: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    marginTop: 8,
  },
  seasonText: {
    color: '#ffc107',
    fontSize: 14,
    fontWeight: '600',
  },
  screenSubtitle: {
    color: '#9ca3af',
    fontSize: 14,
    marginTop: 4,
  },
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.7)',
    justifyContent: 'center',
    alignItems: 'center',
  },
  pickerModal: {
    backgroundColor: '#0f172a',
    borderRadius: 16,
    padding: 20,
    width: '80%',
    maxWidth: 300,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  pickerTitle: {
    color: '#ffffff',
    fontSize: 18,
    fontWeight: 'bold',
    marginBottom: 16,
    textAlign: 'center',
  },
  pickerOption: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: 14,
    paddingHorizontal: 16,
    borderRadius: 8,
    marginBottom: 8,
    backgroundColor: '#1e293b',
  },
  pickerOptionActive: {
    backgroundColor: '#1e3a5f',
    borderWidth: 1,
    borderColor: '#ffc107',
  },
  pickerOptionText: {
    color: '#ffffff',
    fontSize: 16,
  },
  pickerOptionTextActive: {
    color: '#ffc107',
    fontWeight: 'bold',
  },
  filterButton: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#0f3d30',
    paddingHorizontal: 14,
    paddingVertical: 12,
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
  playerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 12,
  },
  rankContainer: {
    width: 32,
    height: 32,
    borderRadius: 8,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 12,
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
    flex: 1,
  },
  playerName: {
    color: '#ffffff',
    fontWeight: 'bold',
    fontSize: 16,
  },
  teamName: {
    color: '#9ca3af',
    fontSize: 13,
    marginTop: 2,
  },
  divisionTag: {
    backgroundColor: '#1e3a5f',
    alignSelf: 'flex-start',
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 4,
    marginTop: 4,
  },
  divisionText: {
    color: '#10b981',
    fontSize: 10,
    fontWeight: '600',
  },
  goalsContainer: {
    alignItems: 'center',
  },
  goalsNumber: {
    color: '#10b981',
    fontSize: 28,
    fontWeight: 'bold',
  },
  goalsLabel: {
    color: '#6b7280',
    fontSize: 11,
  },
  statsRow: {
    flexDirection: 'row',
    justifyContent: 'space-around',
    borderTopWidth: 1,
    borderTopColor: '#1e3a5f',
    paddingTop: 12,
  },
  statItem: {
    alignItems: 'center',
  },
  statValue: {
    color: '#ffffff',
    fontSize: 15,
    fontWeight: '600',
  },
  weightedValue: {
    color: '#ffc107',
  },
  statLabel: {
    color: '#6b7280',
    fontSize: 10,
    marginTop: 2,
  },
  searchContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#1e293b',
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 10,
    marginTop: 12,
    gap: 10,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  searchInput: {
    flex: 1,
    color: '#ffffff',
    fontSize: 14,
    padding: 0,
  },
  searchResultText: {
    color: '#10b981',
    fontSize: 13,
    marginTop: 8,
  },
  emptyContainer: {
    alignItems: 'center',
    paddingVertical: 60,
    gap: 12,
  },
  emptyText: {
    color: '#6b7280',
    fontSize: 14,
  },
});
