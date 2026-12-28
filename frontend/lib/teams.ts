import type { Wool } from '../components/Scarf';
import { address } from './api';

/** A team in the ranking of a season */
export interface Team {
  team_id: string;
  team_name: string;
  colors: Wool;
  rank: number;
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
}

export interface Player {
  rank: number;
  player_name: string;
  team_name: string;
  team_id: string | null;
  colors: Wool;
  division: string;
  goals: number;
  matches: number | null; // Null when the source does not say
  weighted_goals: number;
}

export function teamPath(teamId: string, season?: number): string {
  return address(`/lag/${encodeURIComponent(teamId)}`, { season });
}
