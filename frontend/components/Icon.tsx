import React from 'react';
import { colors } from '../lib/theme';
import { Path, Svg } from './Svg';

const ICONS = {
  back: 'M12.5 4l-6 6 6 6',
  ball: 'M10 16.5a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM10 7l2.8 2-1 3.2H8.2l-1-3.2z',
  close: 'M5 5l10 10M15 5L5 15',
  down: 'M5 7.5l5 5 5-5',
  external: 'M8 5H5v10h10v-3M11 4h5v5M16 4l-7 7',
  heart: 'M10 16S3.5 12 3.5 7.8A3.3 3.3 0 0 1 10 6.6a3.3 3.3 0 0 1 6.5 1.2C16.5 12 10 16 10 16z',
  home: 'M3.5 9.5L10 4l6.5 5.5V16h-13z',
  news: 'M4 5h12v10H4zM7 8h6M7 11h4',
  search: 'M8.5 14a5.5 5.5 0 1 0 0-11 5.5 5.5 0 0 0 0 11zM12.5 12.5l5 5',
  table: 'M4 6h12M4 10h12M4 14h12',
};

export type IconName = keyof typeof ICONS;

interface Props {
  name: IconName;
  size?: number;
  color?: string;
  weight?: number;
  filled?: boolean;
}

/** Always next to a text or inside something with a label, so a screen reader can skip it */
export function Icon({ name, size = 20, color = colors.ink, weight = 2.2, filled }: Props) {
  return (
    <Svg width={size} height={size} viewBox="0 0 20 20" aria-hidden style={{ flexShrink: 0 }}>
      <Path
        d={ICONS[name]}
        fill={filled ? color : 'none'}
        stroke={color}
        strokeWidth={weight}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Svg>
  );
}
