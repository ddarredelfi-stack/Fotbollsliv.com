import React, { useEffect, useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';
import { router, type Href } from 'expo-router';
import { useApi } from '../lib/api';
import { startsWord } from '../lib/format';
import { teamPath, type Team } from '../lib/teams';
import { colors, css, text } from '../lib/theme';
import { Icon } from './Icon';
import { Press } from './Press';
import { TeamList } from './Teams';

export const SHORTEST = 2; // The server wants at least two letters

interface FieldProps {
  value: string;
  onChange: (value: string) => void;
  /** What to write in the field */
  label: string;
  onSubmit?: () => void;
  testID?: string;
}

export function SearchField({ value, onChange, label, onSubmit, testID }: FieldProps) {
  return (
    <View style={[styles.field, css('field')]}>
      <Icon name="search" size={22} />
      <TextInput
        style={[text(17), styles.input]}
        value={value}
        onChangeText={onChange}
        onSubmitEditing={onSubmit}
        placeholder={label}
        placeholderTextColor={colors.muted}
        aria-label={label}
        autoCorrect={false}
        autoComplete="off"
        enterKeyHint="search"
        testID={testID}
      />
      {!!value && (
        <Press style={styles.clear} onPress={() => onChange('')} aria-label="Rensa" testID={testID && `${testID}-clear`}>
          <Icon name="close" size={18} />
        </Press>
      )}
    </View>
  );
}

/** Search among all teams of the season. The page has to show the answer, so it can look different on different pages. */
export function useTeamSearch(value: string, params?: { season?: number; division?: string }) {
  const q = value.trim();
  const enabled = q.length >= SHORTEST;
  const { data, error, isPlaceholderData } = useApi<{ results: Team[]; total: number }>(
    '/search-teams', { q, ...params }, { enabled, keepPrevious: true }
  );
  return {
    found: enabled ? data : undefined,
    /** False while the answer is about what was in the field before */
    isCurrent: enabled && !!data && !isPlaceholderData,
    error: enabled ? error : null,
  };
}

/** Write a name and get to the team, or choose it if there is an onPick */
export function TeamSearch({ season, onPick, label = 'Skriv ditt lag', testID }: {
  season?: number; onPick?: (team: Team) => void; label?: string; testID?: string;
}) {
  const [value, setValue] = useState('');
  const [isSubmitted, setIsSubmitted] = useState(false);
  const { found, isCurrent, error } = useTeamSearch(value, { season });
  // "skil" is more likely to be Skiljebo SK than AFC Eskilstuna
  const teams = found && [true, false]
    .flatMap((isStart) => found.results.filter((team) => startsWord(team.team_name, value) === isStart))
    .slice(0, 6);

  const open = (team: Team) => {
    if (onPick) onPick(team);
    else router.push(teamPath(team.team_id, season) as Href);
  };

  // Enter opens the first team. Somebody who writes fast can be ahead of the server.
  const isAnswered = isSubmitted && isCurrent;
  useEffect(() => {
    if (!isAnswered) return;
    setIsSubmitted(false);
    if (teams?.[0]) open(teams[0]);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once for each time somebody presses Enter
  }, [isAnswered]);

  return (
    <View style={{ gap: 8 }}>
      <SearchField
        value={value}
        onChange={(text) => {
          setValue(text);
          setIsSubmitted(false);
        }}
        label={label}
        onSubmit={() => setIsSubmitted(true)}
        testID={testID}
      />
      <View aria-live="polite">
        {teams && !teams.length && <Text style={text(16, 400, colors.muted)}>Inget lag i tabellen heter så.</Text>}
        {error && <Text style={text(16, 400, colors.muted)}>Det går inte att söka just nu.</Text>}
      </View>
      {!!teams?.length && <TeamList teams={teams} season={season} onPick={onPick} testID={testID && `${testID}-result`} />}
    </View>
  );
}

const styles = StyleSheet.create({
  field: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    height: 54,
    paddingLeft: 18,
    paddingRight: 6,
    borderWidth: 2,
    borderColor: colors.ink,
    borderRadius: 27,
  },
  input: { flex: 1, minWidth: 0, height: '100%', paddingVertical: 0 },
  clear: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
});
