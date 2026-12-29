import React from 'react';
import { colors } from '../lib/theme';
import { Path, Svg } from './Svg';

const ICONS = {
  add: 'M12 5v14M5 12h14',
  ball: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Zm0 5 3.6 2.6-1.4 4.3H9.8l-1.4-4.3Z',
  close: 'm6 6 12 12M18 6 6 18',
  down: 'm5 9 7 7 7-7',
  external: 'M8 5H5v14h14v-3M13 4.5h6.5V11M19 5l-8.5 8.5',
  next: 'm9.5 5 6.5 7-6.5 7',
  news: 'M5 4h11v16H6.5A2.5 2.5 0 0 1 4 17.5V5a1 1 0 0 1 1-1Zm11 5h4v8.5a2.5 2.5 0 0 1-4 2M8 8h5M8 12h5M8 16h3',
  person: 'M12 12.5a4.25 4.25 0 1 0 0-8.5 4.25 4.25 0 0 0 0 8.5ZM4 20.5c.8-3.6 4-5.5 8-5.5s7.2 1.9 8 5.5',
  previous: 'M14.5 5 8 12l6.5 7',
  share: 'M12 15V4M7.5 8 12 3.5 16.5 8M5 13v6.5h14V13',
  shirt: 'M9 4c1.7 1.2 4.3 1.2 6 0l6 3.2L18.7 12 16.5 11v9h-9v-9l-2.2 1L3 7.2Z',
  star: 'm12 3.5 2.6 5.4 5.9.8-4.3 4.1 1.1 5.9L12 16.8l-5.3 2.9 1.1-5.9L3.5 9.7l5.9-.8Z',
  swap: 'M7 4 3.5 7.5 7 11M3.5 7.5H17M17 13l3.5 3.5L17 20M20.5 16.5H7',
  table: 'M4 6h2M4 12h2M4 18h2M9.5 6H20M9.5 12H20M9.5 18H20',
  tick: 'm5 12.5 4.5 4.5L19 7',
};

export type IconName = keyof typeof ICONS;

interface Props {
  name: IconName;
  size?: number;
  /** On the site it can be "currentColor", the same as the text around it */
  color?: string;
  weight?: number;
}

/** Always next to a text or inside something with a label, so a screen reader can skip it */
export function Icon({ name, size = 20, color = colors.ink, weight = 2.2 }: Props) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" aria-hidden style={{ flexShrink: 0 }}>
      <Path
        d={ICONS[name]}
        fill="none"
        stroke={color}
        strokeWidth={weight}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Svg>
  );
}
