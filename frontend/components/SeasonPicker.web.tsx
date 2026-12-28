import React from 'react';
import { useSeason } from '../lib/seasons';

/** The browser's own list to choose from. How it looks is in app/+html.tsx. */
export function SeasonPicker() {
  const { season, seasons, choose } = useSeason();
  return (
    <select
      className="season"
      aria-label="Säsong"
      data-testid="season-picker"
      value={season}
      onChange={(event) => choose(Number(event.target.value))}
    >
      {seasons.map((year) => (
        <option key={year} value={year}>
          Säsongen {year}
        </option>
      ))}
    </select>
  );
}
