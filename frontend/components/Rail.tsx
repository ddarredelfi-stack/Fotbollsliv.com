import { router, type Href } from 'expo-router';
import React, { useRef, useState } from 'react';
import { FlatList, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { useApi } from '../lib/api';
import { placeAmong } from '../lib/format';
import { teamPath, type Numbered, type TeamShirt } from '../lib/teams';
import { heading, text } from '../lib/theme';
import { Press, RoundButton } from './Press';
import { TeamSearch } from './Search';
import { Shirt } from './Shirt';
import { Title } from './Texts';
import { Wall } from './Wall';

export interface RailProps {
  /** The first teams in the table. The others that have a number come when the page is on the screen. */
  teams: Numbered<TeamShirt>[];
  /** How many that have a number */
  total: number;
  title: string;
  /** Under the title on a computer */
  about: string;
}

/** The first thing in the apps: a wall for each team, to pull to the side. The site has Rail.web.tsx. */
export function Rail({ teams: first, total, title }: RailProps) {
  const { width, height: window } = useWindowDimensions();
  const height = Math.max(480, Math.min(760, window - 220)); // The rest is for the bars above and below the page
  const list = useRef<FlatList<Numbered<TeamShirt>>>(null);
  const [current, setCurrent] = useState(0);
  const { data } = useApi<{ teams: Numbered<TeamShirt>[] }>('/teams-list');
  const teams = data?.teams ?? first;

  const go = (index: number) => {
    list.current?.scrollToIndex({ index, animated: Math.abs(index - current) < 3 });
    setCurrent(index);
  };
  const find = (team: TeamShirt) => {
    const index = teams.findIndex(({ team_id }) => team_id === team.team_id);
    if (index < 0) router.push(teamPath(team.team_id) as Href); // It has no number yet, or the others are still on their way
    else go(index);
  };

  return (
    <View style={{ height }}>
      <FlatList
        ref={list}
        data={teams}
        horizontal
        pagingEnabled
        showsHorizontalScrollIndicator={false}
        initialNumToRender={2}
        windowSize={5}
        keyExtractor={(team) => team.team_id}
        getItemLayout={(_, index) => ({ length: width, offset: width * index, index })}
        onMomentumScrollEnd={(event) => setCurrent(Math.round(event.nativeEvent.contentOffset.x / width))}
        renderItem={({ item: team }) => (
          <Wall of={team} style={{ width, height }}>
            <Press href={teamPath(team.team_id)} style={styles.link} aria-label={`${team.team_name}, plats ${team.rank}`}>
              <Shirt of={team.shirt} shadow style={{ width: Math.min(width, height * 0.62) }} />
              <View style={styles.text}>
                <Text style={heading(29, team.wall_text, 1)}>{team.team_name}</Text>
                <Text style={[text(15, 500, team.wall_text, 1.3), styles.place]}>{placeAmong(team.rank, total)}</Text>
              </View>
            </Press>
          </Wall>
        )}
      />
      <Title style={[styles.title, { color: teams[current].wall_text }]}>{title}</Title>
      <View style={styles.arrows}>
        <RoundButton icon="previous" kind="white" aria-label="Föregående tröja" onPress={() => go(current - 1)} disabled={!current} />
        <RoundButton
          icon="next" kind="white" aria-label="Nästa tröja" onPress={() => go(current + 1)} disabled={current === teams.length - 1}
        />
      </View>
      <TeamSearch onPick={find} isUp style={styles.search} testID="home-search" />
    </View>
  );
}

const styles = StyleSheet.create({
  title: { position: 'absolute', left: 20, right: 20, top: 12 },
  link: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  text: { position: 'absolute', left: 20, right: 128, bottom: 96 },
  place: { marginTop: 4 },
  arrows: { position: 'absolute', right: 16, bottom: 93, flexDirection: 'row', gap: 8 },
  search: { position: 'absolute', left: 16, right: 16, bottom: 18 },
});
