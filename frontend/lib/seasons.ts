import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import axios from 'axios';
import { API_BASE } from './config';

/**
 * Which season to show. Until the user picks one, `selectedSeason` is undefined and the backend uses the latest
 * season with played matches. `season` is the year to show on screen (undefined until the backend has answered).
 */
export function useSeasons() {
  const [selectedSeason, setSelectedSeason] = useState<number>();
  const { data } = useQuery({
    queryKey: ['seasons'],
    queryFn: async () => {
      const res = await axios.get(`${API_BASE}/seasons`);
      return res.data as { seasons: number[]; default_season: number };
    },
  });

  return {
    season: selectedSeason ?? data?.default_season,
    seasons: data?.seasons ?? [],
    selectedSeason,
    setSelectedSeason,
  };
}

// Shown until the backend has answered. The real ones are set in the admin panel.
const STANDARD_MULTIPLIERS: Record<string, number> = {
  Allsvenskan: 3, Superettan: 2.5, 'Division 1': 2, 'Division 2': 1.6, 'Division 3': 1.3,
  'Division 4': 1, 'Division 5': 0.8, 'Division 6': 0.6, 'Division 7': 0.4,
};

/**
 * The divisions that the user can choose between, from the top down. Not all of them have top scorers. The multipliers
 * are for all divisions in Sweden, also those that we have no results for.
 */
export function useDivisions(season?: number) {
  const { data } = useQuery({
    queryKey: ['divisions', season],
    queryFn: async () => {
      const res = await axios.get(`${API_BASE}/divisions`, { params: { season } });
      return res.data as { divisions: string[]; scorer_divisions: string[]; multipliers: Record<string, number> };
    },
  });

  return {
    divisions: data?.divisions ?? [],
    scorerDivisions: data?.scorer_divisions ?? [],
    multipliers: data?.multipliers ?? STANDARD_MULTIPLIERS,
  };
}
