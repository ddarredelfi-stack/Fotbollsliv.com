import { router, type Href } from 'expo-router';
import React, { memo, useLayoutEffect, useRef, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { useApi } from '../lib/api';
import { placeAmong } from '../lib/format';
import { useWhenReady } from '../lib/navigation';
import { teamPath, type Numbered, type TeamShirt } from '../lib/teams';
import { colors, css, heading, text } from '../lib/theme';
import { RoundButton } from './Press';
import type { RailProps } from './Rail';
import { TeamSearch } from './Search';
import { Shirt } from './Shirt';
import { Spoken, Title } from './Texts';
import { onWall } from './Wall';

/** Where the walls were when somebody left the start page. They are in the same place when they come back. */
let last = 0;

/**
 * A wall for each team, next to each other in the order of the table. The browser scrolls them with a finger or a mouse, and
 * the search, the buttons and the arrows on the keyboard move them too. Only the walls that are close have a shirt.
 */
export function Rail({ teams: first, total, title, about }: RailProps) {
  const element = useRef<HTMLDivElement>(null);
  const [start] = useState(last);
  const [current, setCurrent] = useState(start);
  const [said, setSaid] = useState('');
  /** Where the walls are on their way to, so that it is possible to press many times */
  const target = useRef<number>(undefined);
  const { data } = useApi<{ teams: Numbered<TeamShirt>[] }>('/teams-list', {}, { enabled: !!useWhenReady(true) });
  const teams = data?.teams ?? first;
  const isWhite = teams[Math.min(current, teams.length - 1)].wall_text === colors.white;

  const wallWidth = () => element.current!.firstElementChild!.getBoundingClientRect().width;
  const move = (index: number, behavior: ScrollBehavior) => element.current!.scrollTo({ left: index * wallWidth(), behavior });

  useLayoutEffect(() => {
    if (last) move(last, 'instant');
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once, when somebody comes back to the page
  }, []);

  const go = (to: number) => {
    const index = Math.max(0, Math.min(teams.length - 1, to));
    const isStill = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    // It would take too long to go past half of the table, so then it begins next to the team
    if (Math.abs(index - current) > 2 && !isStill) move(index + (index > current ? -1 : 1), 'instant');
    move(index, isStill ? 'instant' : 'smooth');
    target.current = index;
    setSaid(`${teams[index].team_name} är ${placeAmong(teams[index].rank, total).toLowerCase()}.`);
  };
  const step = (steps: number) => go((target.current ?? current) + steps);

  const scrolled = () => {
    last = Math.min(teams.length - 1, Math.round(element.current!.scrollLeft / wallWidth()));
    if (last === target.current) target.current = undefined;
    setCurrent(last);
  };
  const letGo = () => {
    target.current = undefined;
  };

  const pressKey = (event: React.KeyboardEvent) => {
    if (event.target !== event.currentTarget) return;
    if (event.key === 'Enter') router.push(teamPath(teams[current].team_id) as Href);
    if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
    event.preventDefault();
    step(event.key === 'ArrowRight' ? 1 : -1);
  };

  const find = (team: TeamShirt) => {
    const index = teams.findIndex(({ team_id }) => team_id === team.team_id);
    if (index < 0) router.push(teamPath(team.team_id) as Href); // It has no number yet, or the others are still on their way
    else go(index);
  };

  return (
    <View role="region" aria-label="Lagens tröjor i tabellordning" style={css(isWhite ? 'start white-logo white-account' : 'start')}>
      <div
        className="rail"
        ref={element}
        role="group"
        aria-label="Bläddra bland tröjorna med piltangenterna"
        tabIndex={0}
        onScroll={scrolled}
        onWheel={letGo}
        onTouchStart={letGo}
        onKeyDown={pressKey}
      >
        {/* The browser follows a wall that gets another place. The first one is always the same, so that the row still begins
            with number one when another team is that in the newer figures. */}
        {teams.map((team, i) => (
          <Slot
            key={i ? team.team_id : 'first'}
            team={team}
            total={total}
            isNear={i > current - 3 && i < current + 6}
            isFirst={i === start}
          />
        ))}
      </div>
      <Title style={[styles.title, css('start-title')]}>{title}</Title>
      <Text style={[text(18, 400, colors.muted, 1.5), styles.about, css('start-help wide-text')]}>{about}</Text>
      <View style={[styles.arrows, css('arrows')]}>
        <RoundButton
          icon="previous" kind="white" aria-label="Föregående tröja" onPress={() => step(-1)} disabled={!current}
          style={css('arrow')} testID="previous-shirt-btn"
        />
        <RoundButton
          icon="next" kind="white" aria-label="Nästa tröja" onPress={() => step(1)} disabled={current === teams.length - 1}
          style={css('arrow')} testID="next-shirt-btn"
        />
      </View>
      <TeamSearch onPick={find} style={[styles.search, css('start-search')]} testID="home-search" />
      <Spoken isLive>{said}</Spoken>
    </View>
  );
}

const Slot = memo(function Slot({ team, total, isNear, isFirst }: {
  team: Numbered<TeamShirt>; total: number; isNear: boolean; isFirst: boolean;
}) {
  const path = teamPath(team.team_id);
  return (
    <a
      className={`wall rail-wall${onWall(team)}`}
      href={path}
      tabIndex={-1}
      aria-label={`${team.team_name}, plats ${team.rank}`}
      style={{ backgroundColor: team.wall }}
      onClick={(event) => {
        if (event.metaKey || event.ctrlKey || event.shiftKey) return; // The browser opens a new tab or window
        event.preventDefault();
        router.push(path as Href);
      }}
    >
      {isNear && (
        <>
          {/* A browser shows the old picture until the new one is here, so another team has to begin without one */}
          <Shirt key={team.team_id} of={team.shirt} shadow isFirst={isFirst} style={css('rail-shirt')} />
          <View style={[styles.text, css('rail-text')]}>
            <Text style={[heading(29, team.wall_text, 1), css('rail-name')]}>{team.team_name}</Text>
            <Text style={[text(15, 500, team.wall_text, 1.3), styles.place, css('rail-place')]}>{placeAmong(team.rank, total)}</Text>
          </View>
        </>
      )}
    </a>
  );
});

const styles = StyleSheet.create({
  title: { position: 'absolute', left: 20, right: 20, top: 74 },
  about: { position: 'absolute' },
  text: { position: 'absolute', left: 20, right: 128, bottom: 96 },
  place: { marginTop: 4 },
  arrows: { position: 'absolute', right: 16, bottom: 93, flexDirection: 'row', gap: 8 },
  search: { position: 'absolute', left: 16, right: 16, bottom: 18 },
});
