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

/** The divisions that the user can choose between, from the top down. Not all of them have top scorers. */
export function useDivisions(season?: number) {
  const { data } = useQuery({
    queryKey: ['divisions', season],
    queryFn: async () => {
      const res = await axios.get(`${API_BASE}/divisions`, { params: { season } });
      return res.data as { divisions: string[]; scorer_divisions: string[] };
    },
  });

  return { divisions: data?.divisions ?? [], scorerDivisions: data?.scorer_divisions ?? [] };
}
