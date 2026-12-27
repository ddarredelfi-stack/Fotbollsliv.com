import React, { useEffect, useState, useMemo } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  ActivityIndicator,
  TextInput,
  Modal,
  FlatList,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { useQuery } from '@tanstack/react-query';
import { useLocalSearchParams } from 'expo-router';
import axios from 'axios';
import { ErrorState } from '../components/ErrorState';
import { API_BASE } from '../lib/config';
import { errorMessage } from '../lib/errors';
import { matches, teamInitials } from '../lib/format';
import { goBack } from '../lib/navigation';

interface TeamData {
  rank: number;
  team_name: string;
  division: string;
  county: string;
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

function TeamPicker({ 
  teams, 
  selected, 
  onSelect, 
  label 
}: { 
  teams: string[]; 
  selected: string; 
  onSelect: (t: string) => void; 
  label: string;
}) {
  const [visible, setVisible] = useState(false);
  const [search, setSearch] = useState('');

  const filtered = useMemo(() => {
    return teams.filter(t => matches(t, search));
  }, [teams, search]);

  return (
    <>
      <TouchableOpacity 
        style={styles.pickerButton} 
        onPress={() => setVisible(true)}
        testID={`team-picker-${label}`}
      >
        <Text style={styles.pickerLabel}>{label}</Text>
        <Text style={styles.pickerValue} numberOfLines={1}>
          {selected || 'Välj lag...'}
        </Text>
        <Ionicons name="chevron-down" size={16} color="#ffc107" />
      </TouchableOpacity>

      <Modal visible={visible} transparent animationType="fade" onRequestClose={() => setVisible(false)}>
        <TouchableOpacity style={styles.modalOverlay} activeOpacity={1} onPress={() => setVisible(false)}>
          <View style={styles.modalContent} onStartShouldSetResponder={() => true}>
            <Text style={styles.modalTitle}>Välj {label.toLowerCase()}</Text>
            <View style={styles.searchBox}>
              <Ionicons name="search" size={18} color="#6b7280" />
              <TextInput
                style={styles.searchInput}
                placeholder="Sök lag..."
                placeholderTextColor="#6b7280"
                value={search}
                onChangeText={setSearch}
                autoFocus
              />
            </View>
            <FlatList
              data={filtered}
              keyExtractor={(item) => item}
              style={styles.teamList}
              renderItem={({ item }) => (
                <TouchableOpacity
                  style={[styles.teamOption, item === selected && styles.teamOptionActive]}
                  onPress={() => { onSelect(item); setVisible(false); setSearch(''); }}
                >
                  <Text style={[styles.teamOptionText, item === selected && styles.teamOptionTextActive]}>
                    {item}
                  </Text>
                  {item === selected && <Ionicons name="checkmark" size={18} color="#ffc107" />}
                </TouchableOpacity>
              )}
              ListEmptyComponent={<Text style={styles.emptyText}>Inga lag hittades</Text>}
            />
          </View>
        </TouchableOpacity>
      </Modal>
    </>
  );
}

function StatRow({ label, val1, val2, higherBetter = true }: { label: string; val1: number; val2: number; higherBetter?: boolean }) {
  const better1 = higherBetter ? val1 > val2 : val1 < val2;
  const better2 = higherBetter ? val2 > val1 : val2 < val1;

  return (
    <View style={styles.statRow}>
      <Text style={[styles.statVal, better1 && styles.statWinner]}>{val1}</Text>
      <Text style={styles.statLabel}>{label}</Text>
      <Text style={[styles.statVal, better2 && styles.statWinner]}>{val2}</Text>
    </View>
  );
}

function winRate(team: TeamData): number {
  return team.matches_played > 0 ? Math.round((team.wins / team.matches_played) * 100) : 0;
}

export default function JamforScreen() {
  const { preselect, season } = useLocalSearchParams<{ preselect?: string; season?: string }>();
  const [team1Name, setTeam1Name] = useState('');
  const [team2Name, setTeam2Name] = useState('');

  useEffect(() => {
    if (preselect) setTeam1Name(preselect);
  }, [preselect]);

  const { data: teamsData, error: teamsError } = useQuery({
    queryKey: ['teams-list', season],
    queryFn: async () => {
      const res = await axios.get(`${API_BASE}/teams-list`, { params: { season } });
      return res.data as { teams: string[]; season: number };
    },
  });

  const canCompare = !!(team1Name && team2Name && team1Name !== team2Name);

  const { data: comparison, isLoading, error } = useQuery({
    queryKey: ['compare', team1Name, team2Name, season],
    queryFn: async () => {
      const res = await axios.get(`${API_BASE}/compare-teams`, { params: { team1: team1Name, team2: team2Name, season } });
      return res.data as { team1: TeamData; team2: TeamData };
    },
    enabled: canCompare,
  });

  const t1 = comparison?.team1;
  const t2 = comparison?.team2;

  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <ScrollView style={styles.scrollView} showsVerticalScrollIndicator={false}>
        {/* Header */}
        <View style={styles.header}>
          <TouchableOpacity style={styles.backButton} onPress={goBack} testID="compare-back-btn">
            <Ionicons name="arrow-back" size={22} color="#fff" />
          </TouchableOpacity>
          <View>
            <Text style={styles.headerTitle}>Jämför lag</Text>
            <Text style={styles.headerSub}>Säsong {teamsData?.season}</Text>
          </View>
        </View>

        {/* Team Selectors */}
        <View style={styles.selectorsRow}>
          <View style={styles.selectorCol}>
            <TeamPicker
              teams={teamsData?.teams || []}
              selected={team1Name}
              onSelect={setTeam1Name}
              label="Lag 1"
            />
          </View>
          <View style={styles.vsCircle}>
            <Text style={styles.vsText}>VS</Text>
          </View>
          <View style={styles.selectorCol}>
            <TeamPicker
              teams={teamsData?.teams || []}
              selected={team2Name}
              onSelect={setTeam2Name}
              label="Lag 2"
            />
          </View>
        </View>

        {teamsError && !teamsData && <ErrorState error={teamsError} />}

        {!canCompare && teamsData && (
          <View style={styles.promptCard}>
            <Ionicons name="swap-horizontal" size={40} color="#1e3a5f" />
            <Text style={styles.promptText}>Välj två olika lag ovan för att jämföra deras statistik</Text>
          </View>
        )}

        {isLoading && canCompare && (
          <ActivityIndicator size="large" color="#ffc107" style={{ marginTop: 40 }} />
        )}

        {error && canCompare && (
          <View style={styles.errorCard}>
            <Ionicons name="alert-circle" size={24} color="#ef4444" />
            <Text style={styles.errorText}>{errorMessage(error)}</Text>
          </View>
        )}

        {t1 && t2 && (
          <View style={styles.comparisonCard} testID="comparison-results">
            {/* Team Headers */}
            <View style={styles.teamHeaders}>
              <View style={styles.teamHeaderCol}>
                <View style={styles.teamBadge}>
                  <Text style={styles.badgeText}>{teamInitials(t1.team_name)}</Text>
                </View>
                <Text style={styles.teamNameSmall} numberOfLines={1}>{t1.team_name}</Text>
                <Text style={styles.divisionSmall}>{t1.division}</Text>
              </View>
              <View style={styles.teamHeaderCol}>
                <View style={styles.teamBadge}>
                  <Text style={styles.badgeText}>{teamInitials(t2.team_name)}</Text>
                </View>
                <Text style={styles.teamNameSmall} numberOfLines={1}>{t2.team_name}</Text>
                <Text style={styles.divisionSmall}>{t2.division}</Text>
              </View>
            </View>

            {/* Stats Comparison */}
            <View style={styles.statsSection}>
              <Text style={styles.statsTitle}>Tabellplacering</Text>
              <StatRow label="Ranking" val1={t1.rank} val2={t2.rank} higherBetter={false} />
              <StatRow label="Viktade poäng" val1={t1.weighted_points} val2={t2.weighted_points} />
              <StatRow label="Poäng" val1={t1.points} val2={t2.points} />
            </View>

            <View style={styles.statsSection}>
              <Text style={styles.statsTitle}>Matcher</Text>
              <StatRow label="Spelade" val1={t1.matches_played} val2={t2.matches_played} />
              <StatRow label="Vinster" val1={t1.wins} val2={t2.wins} />
              <StatRow label="Oavgjort" val1={t1.draws} val2={t2.draws} />
              <StatRow label="Förluster" val1={t1.losses} val2={t2.losses} higherBetter={false} />
            </View>

            <View style={styles.statsSection}>
              <Text style={styles.statsTitle}>Mål</Text>
              <StatRow label="Gjorda mål" val1={t1.goals_for} val2={t2.goals_for} />
              <StatRow label="Insläppta" val1={t1.goals_against} val2={t2.goals_against} higherBetter={false} />
              <StatRow label="Målskillnad" val1={t1.goal_difference} val2={t2.goal_difference} />
            </View>

            {/* Win Rate Visual */}
            <View style={styles.winRateSection}>
              <Text style={styles.statsTitle}>Vinstprocent</Text>
              <View style={styles.barContainer}>
                <View style={[styles.barLeft, { flex: winRate(t1) || 1 }]} />
                <View style={[styles.barRight, { flex: winRate(t2) || 1 }]} />
              </View>
              <View style={styles.barLabels}>
                <Text style={styles.barLabel}>{winRate(t1)}%</Text>
                <Text style={styles.barLabel}>{winRate(t2)}%</Text>
              </View>
            </View>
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
  selectorsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 16,
    gap: 8,
    marginBottom: 20,
  },
  selectorCol: { flex: 1 },
  vsCircle: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
  },
  vsText: { color: '#ffc107', fontWeight: 'bold', fontSize: 12 },
  pickerButton: {
    backgroundColor: '#0f172a',
    borderRadius: 12,
    padding: 14,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  pickerLabel: { color: '#9ca3af', fontSize: 11, marginBottom: 4 },
  pickerValue: { color: '#fff', fontSize: 14, fontWeight: '600', marginBottom: 2 },
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.7)',
    justifyContent: 'center',
    alignItems: 'center',
  },
  modalContent: {
    backgroundColor: '#0f172a',
    borderRadius: 16,
    padding: 20,
    width: '85%',
    maxHeight: '70%',
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  modalTitle: { color: '#fff', fontSize: 18, fontWeight: 'bold', marginBottom: 14, textAlign: 'center' },
  searchBox: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#1e293b',
    borderRadius: 8,
    paddingHorizontal: 12,
    marginBottom: 12,
    gap: 8,
  },
  searchInput: { flex: 1, color: '#fff', fontSize: 14, paddingVertical: 10 },
  teamList: { maxHeight: 300 },
  teamOption: {
    paddingVertical: 12,
    paddingHorizontal: 14,
    borderRadius: 8,
    marginBottom: 4,
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  teamOptionActive: { backgroundColor: '#1e3a5f' },
  teamOptionText: { color: '#fff', fontSize: 14 },
  teamOptionTextActive: { color: '#ffc107', fontWeight: '600' },
  emptyText: { color: '#6b7280', textAlign: 'center', padding: 20 },
  promptCard: {
    alignItems: 'center',
    paddingVertical: 50,
    paddingHorizontal: 30,
    gap: 14,
  },
  promptText: { color: '#6b7280', fontSize: 14, textAlign: 'center', lineHeight: 20 },
  errorCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    backgroundColor: '#1e293b',
    margin: 16,
    padding: 16,
    borderRadius: 12,
  },
  errorText: { color: '#ef4444', fontSize: 14 },
  comparisonCard: {
    marginHorizontal: 16,
    backgroundColor: '#0f172a',
    borderRadius: 16,
    padding: 20,
    borderWidth: 1,
    borderColor: '#1e3a5f',
  },
  teamHeaders: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginBottom: 24,
  },
  teamHeaderCol: { alignItems: 'center', flex: 1 },
  teamBadge: {
    width: 48,
    height: 48,
    borderRadius: 10,
    backgroundColor: '#1e3a5f',
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 8,
  },
  badgeText: { color: '#ffc107', fontWeight: 'bold', fontSize: 13 },
  teamNameSmall: { color: '#fff', fontSize: 13, fontWeight: '600', textAlign: 'center' },
  divisionSmall: { color: '#9ca3af', fontSize: 11, marginTop: 2 },
  statsSection: {
    marginBottom: 20,
    borderTopWidth: 1,
    borderTopColor: '#1e3a5f',
    paddingTop: 16,
  },
  statsTitle: { color: '#9ca3af', fontSize: 11, fontWeight: '600', textTransform: 'uppercase', letterSpacing: 1, marginBottom: 12 },
  statRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: 8,
  },
  statVal: { color: '#fff', fontSize: 16, fontWeight: '600', width: 60, textAlign: 'center' },
  statWinner: { color: '#10b981' },
  statLabel: { color: '#9ca3af', fontSize: 13, flex: 1, textAlign: 'center' },
  winRateSection: {
    borderTopWidth: 1,
    borderTopColor: '#1e3a5f',
    paddingTop: 16,
  },
  barContainer: {
    flexDirection: 'row',
    height: 12,
    borderRadius: 6,
    overflow: 'hidden',
    marginTop: 8,
  },
  barLeft: { backgroundColor: '#ffc107', borderTopLeftRadius: 6, borderBottomLeftRadius: 6 },
  barRight: { backgroundColor: '#3b82f6', borderTopRightRadius: 6, borderBottomRightRadius: 6 },
  barLabels: { flexDirection: 'row', justifyContent: 'space-between', marginTop: 6 },
  barLabel: { color: '#9ca3af', fontSize: 12 },
});
