import React, { useEffect, useId, useState } from 'react';
import {
  Keyboard, Platform, StyleSheet, Text, TextInput, View, type NativeSyntheticEvent, type StyleProp,
  type TextInputKeyPressEventData, type TextInputProps, type ViewStyle,
} from 'react-native';
import { router, type Href } from 'expo-router';
import { useApi } from '../lib/api';
import { tellGoogle } from '../lib/consent';
import { seriesName } from '../lib/format';
import { teamPath, type Team } from '../lib/teams';
import { colors, css, text } from '../lib/theme';
import { Icon } from './Icon';
import { Button, Press } from './Press';
import { Shirt } from './Shirt';
import { spokenPlace } from './Teams';
import { Spoken } from './Texts';

const isWeb = Platform.OS === 'web';

interface FieldProps extends Omit<TextInputProps, 'style'> {
  /** For those who listen to the page */
  label: string;
  /** Lower, next to other things to choose */
  isLow?: boolean;
  /** At the end of the field */
  children?: React.ReactNode;
}

/** A field with room for a button in it */
export function SearchField({ label, isLow, children, ...props }: FieldProps) {
  return (
    <View style={[styles.field, isLow && styles.low, css('field')]}>
      <TextInput
        style={[text(17, 500, colors.ink, 1.3), styles.input]}
        placeholderTextColor={colors.muted}
        aria-label={label}
        autoCorrect={false}
        autoComplete="off"
        enterKeyHint="search"
        {...props}
      />
      {children}
    </View>
  );
}

/** For a list that gets shorter while somebody is writing */
export function FilterField({ value, onChange, label, testID }: {
  value: string; onChange: (value: string) => void; label: string; testID?: string;
}) {
  return (
    <SearchField label={label} placeholder={label} value={value} onChangeText={onChange} isLow testID={testID}>
      {!!value && (
        <Press style={styles.clear} onPress={() => onChange('')} aria-label="Rensa" testID={testID && `${testID}-clear`}>
          <Icon name="close" size={18} />
        </Press>
      )}
    </SearchField>
  );
}

interface Props {
  /** What to do with the team. Without it the page of the team is opened. */
  onPick?: (team: Team) => void;
  /** For those who listen to the page */
  label?: string;
  placeholder?: string;
  /** What is on the button */
  button?: string;
  /** Another season than the latest */
  season?: number;
  /** The answers are above the field, since that is at the bottom of the screen */
  isUp?: boolean;
  isLow?: boolean;
  autoFocus?: boolean;
  style?: StyleProp<ViewStyle>;
  testID?: string;
}

/** Write a name or a town and choose one of the teams, with the mouse, a finger or the arrows on the keyboard */
export function TeamSearch({
  onPick, label = 'Sök lag eller ort', placeholder = 'Skriv lag eller ort', button = 'Sök', season, isUp, isLow, autoFocus,
  style, testID,
}: Props) {
  const id = useId();
  const [value, setValue] = useState('');
  const [isOpen, setIsOpen] = useState(false);
  const [marked, setMarked] = useState(-1);
  const [isSubmitted, setIsSubmitted] = useState(false);

  const q = value.trim();
  const { data, error, isPlaceholderData } = useApi<{ results: Team[] }>(
    '/search-teams', { q, season }, { enabled: !!q, keepPrevious: true }
  );
  const teams = q && data ? data.results.slice(0, 6) : [];
  const isCurrent = !!q && !!data && !isPlaceholderData;
  const message =
    q && error ? 'Det går inte att söka just nu.' : isCurrent && q.length > 1 && !teams.length ? 'Inget lag i tabellen heter så.' : '';

  const write = (next: string) => {
    setValue(next);
    setIsOpen(true);
    setMarked(-1);
    setIsSubmitted(false);
  };

  const submit = () => {
    setIsOpen(true);
    setIsSubmitted(true);
  };

  const pick = (team: Team) => {
    write('');
    Keyboard.dismiss(); // On a phone it would be in front of what is shown now
    tellGoogle('search', { search_term: team.team_name }); // The team, and never what somebody wrote
    if (onPick) onPick(team);
    else router.push(teamPath(team.team_id) as Href);
  };

  // Enter and the button choose the marked team, or else the first. Somebody who writes fast can be ahead of the server.
  const isAnswered = isSubmitted && isCurrent;
  useEffect(() => {
    if (!isAnswered) return;
    setIsSubmitted(false);
    const team = teams[Math.max(marked, 0)];
    if (team) pick(team);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once for each time somebody presses Enter
  }, [isAnswered]);

  const pressKey = (event: NativeSyntheticEvent<TextInputKeyPressEventData>) => {
    const { key } = event.nativeEvent;
    if (key === 'Escape') setIsOpen(false);
    if ((key !== 'ArrowDown' && key !== 'ArrowUp') || !teams.length) return;
    event.preventDefault(); // Or else the cursor moves in the text
    setIsOpen(true);
    setMarked((marked + (key === 'ArrowDown' ? 1 : marked < 0 ? 0 : -1) + teams.length) % teams.length);
  };

  const isShown = isOpen && (teams.length > 0 || !!message);
  const combobox = isWeb && {
    role: 'combobox' as const,
    'aria-expanded': isShown && !message,
    'aria-controls': id,
    'aria-autocomplete': 'list',
    'aria-activedescendant': isShown && marked >= 0 ? `${id}-${marked}` : undefined,
  };

  return (
    <View style={[styles.search, isUp && styles.up, style]} role={'search' as 'none'}>
      <SearchField
        label={label}
        placeholder={placeholder}
        value={value}
        onChangeText={write}
        onSubmitEditing={submit}
        blurOnSubmit={false}
        onKeyPress={pressKey}
        onFocus={() => setIsOpen(true)}
        onBlur={() => setIsOpen(false)}
        autoFocus={autoFocus}
        isLow={isLow}
        testID={testID}
        {...combobox}
      >
        <Button title={button} onPress={submit} testID={testID && `${testID}-btn`} />
      </SearchField>
      <Spoken isLive>{message}</Spoken>
      {isShown && !!message && (
        <View style={[styles.results, css('results')]} aria-hidden={isWeb}>
          <Text style={[text(16, 400, colors.muted), styles.message]}>{message}</Text>
        </View>
      )}
      <View
        id={id}
        role={'listbox' as 'list'}
        aria-label="Förslag"
        style={isShown && !message ? [styles.results, css('results')] : styles.closed}
        // The field would otherwise lose its focus, and the list be closed, before the team is chosen
        {...(isWeb && { onMouseDown: (event: Event) => event.preventDefault() })}
        testID={testID && `${testID}-results`}
      >
        {isShown && !message && teams.map((team, i) => (
          <Press
            key={team.team_id}
            id={`${id}-${i}`}
            role="option"
            aria-selected={i === marked}
            tabIndex={-1}
            style={[styles.result, i === marked && styles.marked, css('result')]}
            onPress={() => pick(team)}
            testID={testID && `${testID}-result-${i}`}
          >
            <Shirt of={team.shirt} size="row" label={spokenPlace(team)} style={styles.shirt} />
            <View style={[styles.names, css('result-names')]}>
              <Text style={text(16, 650, colors.ink, 1.25)} numberOfLines={1}>{team.team_name}</Text>
              <Text style={[text(14, 400, colors.muted, 1.25), css('result-series')]} numberOfLines={1}>
                {team.former ? `Hette ${team.former}` : seriesName(team)}
              </Text>
            </View>
          </Press>
        ))}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  field: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    height: 60,
    paddingLeft: 20,
    paddingRight: 5,
    borderWidth: 2,
    borderColor: colors.ink,
    borderRadius: 30,
    backgroundColor: colors.white,
  },
  low: { height: 54, paddingRight: 2, borderRadius: 27 },
  input: { flex: 1, minWidth: 0, height: '100%', paddingVertical: 0 },
  clear: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
  search: { gap: 8 },
  up: { flexDirection: 'column-reverse' },
  // In the apps the answers push away what comes after. On the site they are in front of it.
  results: {
    ...(isWeb && { position: 'absolute', zIndex: 9, left: 0, right: 0, top: '100%', marginTop: 8 }),
    padding: 6,
    borderRadius: 18,
    backgroundColor: colors.white,
    overflow: 'hidden',
    boxShadow: '0 16px 50px rgba(0, 0, 0, 0.3)',
  },
  closed: { display: 'none' },
  result: {
    flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 52, paddingVertical: 6, paddingLeft: 8, paddingRight: 12, borderRadius: 12,
  },
  marked: { backgroundColor: colors.surface },
  shirt: { width: 40 },
  names: { flex: 1, minWidth: 0 },
  message: { paddingVertical: 13, paddingHorizontal: 14 },
});
