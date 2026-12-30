import { address } from './api';

/** What it takes to show the shirt of a team */
export interface TeamShirt {
  team_id: string;
  team_name: string;
  /** What people call the team. It is on the back of the shirt. */
  short_name: string;
  rank: number;
  /** The end of the address of the picture, see components/Shirt.tsx */
  shirt: string;
  /** The wall behind the shirt, and the text on it */
  wall: string;
  wall_text: string;
}

/** A team in the ranking of a season */
export interface Team extends TeamShirt {
  town: string | null;
  /** A year ago. Null if the team is new, or if the two years can not be compared. */
  last_rank: number | null;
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

/** The page of a team always shows its latest season */
export function teamPath(teamId: string): string {
  return `/lag/${encodeURIComponent(teamId)}`;
}

export function comparePath(first: string, second?: string): string {
  return address('/jamfor', { lag1: first, lag2: second });
}
