import React from 'react';
import type { SelectProps } from './Select';

/** The browser's own list to choose from. How it looks is in lib/style.ts. */
export function Select({ label, options, value, onChange, isPlain, testID }: SelectProps) {
  return (
    <select
      className={isPlain ? 'select plain' : 'select'}
      aria-label={label}
      data-testid={testID}
      value={value}
      onChange={(event) => onChange(event.target.value)}
    >
      {options.map(([option, title]) => (
        <option key={option} value={option}>{title}</option>
      ))}
    </select>
  );
}
