import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { capital, daysOf, inWords, whatTheyWaitFor } from '../lib/format';
import { useToday } from '../lib/navigation';
import type { TableAnswer, TeamShirt } from '../lib/teams';
import { colors, css, text } from '../lib/theme';
import { Button } from './Press';
import { Shirt } from './Shirt';
import { Heading } from './Texts';
import { DARK_WALL, GREY_WALL, Wall } from './Wall';

/**
 * Under the shirts on the start page, when there is something to wait for: the next season, or the teams that have not
 * played yet. `waiting` is some of those teams.
 */
export function SeasonNote({ table, waiting }: { table: TableAnswer; waiting: TeamShirt[] }) {
  const { season, start } = table;
  const today = useToday();
  const days = daysOf(start, today);

  if (table.is_over) {
    // An older season has nothing to wait for, and neither has the latest one if the next should have begun
    if (!start || (start.days && !days)) return null;
    return (
      <Wall of={DARK_WALL} style={[styles.note, css('note')]} testID="season-note">
        <Shirt of={`${days ? start.season : season}/sasongen.webp`} shadow style={[styles.shirt, css('note-shirt')]} />
        <Heading level={2} size={31} color={colors.white} style={[styles.short, css('note-title')]}>
          {days ? `Säsongen ${start.season} börjar ${days}` : `Säsongen ${season} är slut`}
        </Heading>
        <Text style={[text(16, 400, colors.onInk, 1.45), styles.below, css('note-text')]}>
          {days
            ? `${start.series ? `${capital(start.series)} är först ut. ` : ''}Numren från ${season} ligger kvar till dess. Sedan får varje lag sitt nya nummer efter sin första match.`
            : `Numret på ryggen är lagets slutliga plats. Det ligger kvar tills säsongen ${start.season} börjar.`}
        </Text>
      </Wall>
    );
  }

  if (!table.waiting || !table.total) return null;
  return (
    <Wall of={GREY_WALL} style={[styles.note, css('note')]} testID="season-note">
      <Heading level={2} size={31} style={css('note-title')}>{capital(inWords(table.waiting))} lag väntar på sitt nummer</Heading>
      <Text style={[text(16, 400, colors.onSurface, 1.45), styles.text, css('note-text')]}>{whatTheyWaitFor(start, today)}</Text>
      <View style={[styles.shirts, css('note-shirts')]} aria-hidden>
        {waiting.map((team) => <Shirt key={team.team_id} of={team.shirt} size="small" style={styles.small} />)}
      </View>
      <Button title="Se lagen som väntar" kind="white" href="/tabell#vantar" style={styles.link} testID="waiting-link" />
    </Wall>
  );
}

const styles = StyleSheet.create({
  note: { marginTop: 20, paddingVertical: 24, paddingHorizontal: 20, borderRadius: 18 },
  shirt: { position: 'absolute', right: 18, top: -6, width: 108 },
  short: { paddingRight: 124 },
  below: { marginTop: 26 },
  text: { marginTop: 12 },
  // They hang close to each other, like in the locker room
  shirts: { flexDirection: 'row', marginTop: 18, marginHorizontal: -8 },
  small: { flex: 1, marginHorizontal: -3 },
  link: { alignSelf: 'flex-start', marginTop: 18 },
});
