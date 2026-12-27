import React, { useState, useCallback } from 'react';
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
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query';
import { router } from 'expo-router';
import axios from 'axios';
import { ErrorState } from '../../components/ErrorState';
import { API_BASE } from '../../lib/config';
import { signed, teamInitials } from '../../lib/format';
import { useSeasons } from '../../lib/seasons';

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
  { value: 'Division 3', label: 'Division 3' },
  { value: 'Division 4', label: 'Division 4' },
  { value: 'Division 5', label: 'Division 5' },
];

export default function TabellScreen() {
  const [page, setPage] = useState(1);
  const [selectedDivision, setSelectedDivision] = useState('');
  const { season: shownSeason, seasons, selectedSeason, setSelectedSeason } = useSeasons();
  const [showDivisionPicker, setShowDivisionPicker] = useState(false);
  const [showSeasonPicker, setShowSeasonPicker] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const searchText = searchQuery.trim();
  const isSearching = searchText.length >= 2;
  const queryClient = useQueryClient();

  const { data, isLoading, error, isRefetching } = useQuery({
    queryKey: ['marathon-table', page, selectedDivision, selectedSeason],
    queryFn: async () => {
      const response = await axios.get(`${API_BASE}/marathon-table`, {
        params: { page, per_page: 25, season: selectedSeason, division: selectedDivision || undefined },
      });
      return response.data;
    },
  });

  const { data: searchData, isLoading: searchLoading, error: searchError } = useQuery({
    queryKey: ['search-teams', searchText, selectedDivision, selectedSeason],
    queryFn: async () => {
      const response = await axios.get(`${API_BASE}/search-teams`, {
        params: { q: searchText, season: selectedSeason, division: selectedDivision || undefined },
      });
      return response.data;
    },
    enabled: isSearching,
    placeholderData: keepPreviousData,
  });

  const displayEntries = isSearching ? (searchData?.results || []) : (data?.entries || []);
  const total = isSearching ? searchData?.total : data?.total;

  const onRefresh = useCallback(() => {
    setPage(1);
    queryClient.invalidateQueries({ queryKey: ['marathon-table'] });
  }, [queryClient]);

  const renderTeamItem = ({ item, index }: { item: TeamEntry; index: number }) => {
    const isTopThree = item.rank <= 3;
    
    return (
      <TouchableOpacity 
        style={[styles.teamCard, isTopThree && styles.topThreeCard]}
        onPress={() => router.push({ pathname: '/team', params: { name: item.team_name, season: shownSeason } })}
        testID={`team-card-${item.rank}`}
      >
        <View style={styles.teamRow}>
          <View style={[styles.rankContainer, isTopThree && styles.topThreeRank]}>
            <Text style={[styles.rankNumber, isTopThree && styles.topThreeRankText]}>
              {item.display_rank || item.rank}
            </Text>
          </View>
          
          <View style={styles.teamInitials}>
            <Text style={styles.initialsText}>
              {teamInitials(item.team_name)}
            </Text>
          </View>
          
          <View style={styles.teamInfo}>
            <Text style={styles.teamName} numberOfLines={1}>{item.team_name}</Text>
            <Text style={styles.teamDivision}>{item.division}</Text>
          </View>
        </View>
        
        <View style={styles.statsRow}>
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
          <View style={styles.goalDiffItem}>
            <Text style={[
              styles.goalDiff,
              item.goal_difference > 0 ? styles.positive : 
              item.goal_difference < 0 ? styles.negative : styles.neutral
            ]}>
              {signed(item.goal_difference)}
            </Text>
            <Text style={styles.statLabel}>+/-</Text>
          </View>
          <View style={styles.vpItem}>
            <Text style={styles.vpValue}>{item.weighted_points.toFixed(1)}</Text>
            <Text style={styles.statLabel}>VP</Text>
          </View>
        </View>
      </TouchableOpacity>
    );
  };

  const renderHeader = () => (
    <View style={styles.headerContainer}>
      <Text style={styles.screenTitle}>Super-Maratontabell</Text>
      
      {/* Search Bar */}
      <View style={styles.searchBar} testID="team-search-bar">
        <Ionicons name="search" size={18} color="#6b7280" />
        <TextInput
          style={styles.searchInput}
          placeholder="Sök lag..."
          placeholderTextColor="#6b7280"
          value={searchQuery}
          onChangeText={setSearchQuery}
          testID="team-search-input"
        />
        {searchQuery.length > 0 && (
          <TouchableOpacity onPress={() => setSearchQuery('')} testID="search-clear-btn">
            <Ionicons name="close-circle" size={18} color="#6b7280" />
          </TouchableOpacity>
        )}
      </View>
      
      {/* Season Selector + Refresh */}
      <View style={styles.filterRow}>
        <TouchableOpacity 
          style={styles.seasonSelector}
          onPress={() => setShowSeasonPicker(true)}
        >
          <Ionicons name="calendar" size={16} color="#ffc107" />
          <Text style={styles.seasonText}>Säsong {shownSeason}</Text>
          <Ionicons name="chevron-down" size={16} color="#ffc107" />
        </TouchableOpacity>
        <TouchableOpacity
          style={styles.refreshBtn}
          onPress={onRefresh}
          testID="refresh-tabell-btn"
        >
          <Ionicons name="refresh" size={16} color="#ffc107" />
          <Text style={styles.refreshBtnText}>{isRefetching ? 'Uppdaterar...' : 'Uppdatera'}</Text>
        </TouchableOpacity>
      </View>
      
      <Text style={styles.screenSubtitle}>
        {total === undefined ? ' ' : `${total.toLocaleString('sv-SE')} ${isSearching ? 'träffar' : 'lag'}`}
        {isSearching && total > displayEntries.length ? `, de ${displayEntries.length} första visas` : ''}
      </Text>
      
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
            {seasons.map((season) => (
              <TouchableOpacity
                key={season}
                style={[
                  styles.pickerOption,
                  shownSeason === season && styles.pickerOptionActive
                ]}
                onPress={() => {
                  setSelectedSeason(season);
                  setPage(1);
                  setShowSeasonPicker(false);
                }}
              >
                <Text style={[
                  styles.pickerOptionText,
                  shownSeason === season && styles.pickerOptionTextActive
                ]}>
                  {season}
                </Text>
                {shownSeason === season && (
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
        <Text style={[styles.headerText, { width: 60 }]}>#</Text>
        <Text style={[styles.headerText, { flex: 1 }]}>Lag</Text>
        <Text style={styles.headerStat}>S</Text>
        <Text style={styles.headerStat}>V</Text>
        <Text style={styles.headerStat}>O</Text>
        <Text style={styles.headerStat}>F</Text>
        <Text style={styles.headerStat}>+/-</Text>
        <Text style={[styles.headerStat, styles.headerVP]}>VP</Text>
      </View>
    </View>
  );

  const renderFooter = () => {
    if (isSearching || !data?.entries?.length) return null;
    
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

  const renderEmpty = () => {
    if (isSearching ? searchLoading : isLoading) {
      return (
        <View style={styles.emptyContainer}>
          <ActivityIndicator size="large" color="#ffc107" />
          <Text style={styles.emptyText}>Laddar tabellen...</Text>
        </View>
      );
    }
    const loadError = isSearching ? searchError : error;
    if (loadError) return <ErrorState error={loadError} />;
    return (
      <View style={styles.emptyContainer}>
        <Ionicons name="search-outline" size={48} color="#4b5563" />
        <Text style={styles.emptyText}>
          {isSearching ? `Inga lag hittades för ”${searchText}”` : `Inga lag att visa för säsong ${shownSeason}`}
        </Text>
      </View>
    );
  };

  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <FlatList
        data={displayEntries}
        renderItem={renderTeamItem}
        keyExtractor={(item, index) => `${item.team_id}-${index}`}
        // Elements, not functions: a new function on every render would recreate the search field and drop its focus
        ListHeaderComponent={renderHeader()}
        ListFooterComponent={renderFooter()}
        ListEmptyComponent={renderEmpty()}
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
  emptyContainer: {
    alignItems: 'center',
    paddingVertical: 60,
    gap: 12,
  },
  emptyText: {
    color: '#9ca3af',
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
  searchBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    backgroundColor: '#0f172a',
    borderRadius: 10,
    paddingHorizontal: 14,
    marginTop: 12,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  searchInput: {
    flex: 1,
    color: '#fff',
    fontSize: 14,
    paddingVertical: 10,
  },
  filterRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginTop: 8,
  },
  seasonSelector: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  refreshBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    backgroundColor: '#1e293b',
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  refreshBtnText: {
    color: '#ffc107',
    fontSize: 11,
    fontWeight: '600',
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
    backgroundColor: '#1e3a5f',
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
    paddingVertical: 10,
    paddingHorizontal: 12,
    marginTop: 16,
    backgroundColor: '#0f172a',
    borderRadius: 8,
  },
  headerText: {
    color: '#9ca3af',
    fontSize: 12,
    fontWeight: '600',
  },
  headerStat: {
    color: '#9ca3af',
    fontSize: 10,
    width: 28,
    textAlign: 'center',
  },
  headerVP: {
    color: '#ffc107',
    width: 40,
  },
  teamCard: {
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 14,
    marginTop: 8,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  topThreeCard: {
    borderColor: '#ffc107',
  },
  teamRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 12,
  },
  rankContainer: {
    width: 28,
    height: 28,
    borderRadius: 6,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 10,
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
  teamInitials: {
    width: 40,
    height: 40,
    borderRadius: 8,
    backgroundColor: '#1e293b',
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 12,
  },
  initialsText: {
    color: '#9ca3af',
    fontWeight: 'bold',
    fontSize: 11,
  },
  teamInfo: {
    flex: 1,
  },
  teamName: {
    color: '#ffffff',
    fontWeight: '600',
    fontSize: 15,
  },
  teamDivision: {
    color: '#9ca3af',
    fontSize: 12,
    marginTop: 2,
  },
  statsRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    borderTopWidth: 1,
    borderTopColor: '#1e3a5f',
    paddingTop: 12,
  },
  statItem: {
    alignItems: 'center',
    width: 28,
  },
  statValue: {
    color: '#ffffff',
    fontWeight: '600',
    fontSize: 14,
  },
  statLabel: {
    color: '#6b7280',
    fontSize: 10,
    marginTop: 2,
  },
  goalDiffItem: {
    alignItems: 'center',
    width: 36,
  },
  goalDiff: {
    fontWeight: '600',
    fontSize: 14,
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
  vpItem: {
    alignItems: 'center',
    width: 48,
  },
  vpValue: {
    color: '#ffc107',
    fontWeight: 'bold',
    fontSize: 15,
  },
  pagination: {
    flexDirection: 'row',
    justifyContent: 'center',
    alignItems: 'center',
    paddingVertical: 20,
    gap: 16,
  },
  pageButton: {
    width: 44,
    height: 44,
    borderRadius: 22,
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
