import React, { startTransition, useEffect, useState } from 'react';
import { View } from 'react-native';
import type { LaterProps } from './Later';

/** The first page that somebody opens is complete in its HTML, from when the site was built. The next ones are not. */
let isFirstPage = typeof window !== 'undefined';

/** Every page calls this */
export function useEndOfFirstPage() {
  useEffect(() => {
    isFirstPage = false;
  }, []);
}

// An empty text means that React does not look at what is inside. It has to be the same object every time, since React
// puts the text in the page if it is a new one.
const UNTOUCHED = { __html: '' };

const WINDOWS = { wide: '(min-width:900px)', narrow: '(max-width:899.98px)' };

/**
 * For what is further down on a long page. It is in the HTML, so it is on the screen and the links in it work from the
 * start. React waits with it until the rest of the page is ready, and then takes a little at a time. A phone would
 * otherwise be too busy to scroll when a page is opened. What is hidden in a window this wide is left as it is.
 */
export function Later({ children, style, width }: LaterProps) {
  const [isDrawn, setIsDrawn] = useState(!isFirstPage);

  useEffect(() => {
    const media = window.matchMedia(width ? WINDOWS[width] : 'all');
    const draw = () => {
      if (media.matches) startTransition(() => setIsDrawn(true));
    };
    draw();
    media.addEventListener('change', draw);
    return () => media.removeEventListener('change', draw);
  }, [width]);

  if (isDrawn) return <View style={style}>{children}</View>;
  return <div suppressHydrationWarning dangerouslySetInnerHTML={UNTOUCHED} />;
}
