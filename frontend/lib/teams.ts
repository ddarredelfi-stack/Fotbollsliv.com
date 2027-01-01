import { address } from './api';

/** What it takes to show the shirt of a team */
export interface TeamShirt {
  team_id: string;
  team_name: string;
  /** What people call the team. It is on the back of the shirt. */
  short_name: string;
  /** The place in the table. Null until the team has played its first match of the season. */
  rank: number | null;
  /** The end of the address of the picture, see components/Shirt.tsx */
  shirt: string;
  /** The wall behind the shirt, and the text on it */
  wall: string;
  wall_text: string;
}

/** A team in the ranking of a season */
export interface Team extends TeamShirt {
  town: string | null;
  /** Where the arrow begins: a week ago, or a year ago when the season is over. Null if there is nothing to compare with. */
  last_rank: number | null;
  since: 'week' | 'year';
  /** Its place at the end of the season before */
  last_year: number | null;
  /** How many places it has climbed since then. Null as long as many teams wait for a number. */
  climbed: number | null;
  /** It was not in the table then */
  is_new: boolean;
  division: string;
  league_group: string;
  county: string;
  matches_played: number;
  wins: number;
  draws: number;
  losses: number;
  goals_for: number;
  goals_against: number;
  goal_difference: number;
  points: number;
  multiplier: number;
  weighted_points: number;
  /** Only when somebody has searched for a name that the team had before */
  former?: string;
}

export type Numbered<T extends TeamShirt = Team> = T & { rank: number };

export const hasNumber = <T extends TeamShirt>(team: T): team is Numbered<T> => team.rank !== null;

/** When something begins that visitors wait for: the next season, or the series that have not begun */
export interface Start {
  season: number;
  /** "3–4 april". Null if nobody has said when. */
  days: string | null;
  /** The last one of the days: "2027-04-04" */
  until: string | null;
  /** Which series it is, for the middle of a sentence. Null if we do not know where the team plays then. */
  series: string | null;
}

/** The ranking of a season */
export interface TableAnswer {
  season: number;
  /** The teams that wait for a number are last */
  entries: Team[];
  /** How many that have a number, and how many that wait */
  total: number;
  waiting: number;
  is_over: boolean;
  start: Start | null;
}

export interface Player {
  rank: number;
  player_name: string;
  team_name: string;
  team_id: string | null;
  shirt: string;
  wall: string;
  wall_text: string;
  division: string;
  goals: number;
  matches: number | null; // Null when the source does not say
  multiplier: number;
  weighted_goals: number;
}

/** Two teams that are close to each other and play in the same series. The best one is first. */
export interface Derby {
  /** The end of the address of its page: "aik-djurgardens-if" */
  slug: string;
  teams: [TeamShirt, TeamShirt];
  series: string;
  county: string;
  /** In kilometres. 0 if they are from the same town. */
  distance: number;
}

/** The page of a team always shows its latest season */
export function teamPath(teamId: string): string {
  return `/lag/${encodeURIComponent(teamId)}`;
}

export function comparePath(first: string, second?: string): string {
  return address('/jamfor', { lag1: first, lag2: second });
}
