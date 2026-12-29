import type { PropsWithChildren } from 'react';
import pages from '../data/pages.json';
import { API_BASE } from '../lib/config';
import { answersOfThisPage, setAnswers } from '../lib/pageData';
import { STYLE } from '../lib/style';
import { colors } from '../lib/theme';

// The HTML around every page on the site. It runs only when the site is built, never in a browser.

setAnswers(pages);

/** After the page, since it is only then that we know what it has asked for */
function PageData() {
  const { answers, missing } = answersOfThisPage();
  const json = JSON.stringify(answers).replace(/</g, '\\u003c');
  return (
    <>
      <script id="page-data" type="application/json" dangerouslySetInnerHTML={{ __html: json }} />
      {/* The browser can get the rest while the code is on its way */}
      {missing.map((address) => (
        <link key={address} rel="preload" as="fetch" crossOrigin="anonymous" href={API_BASE + address} />
      ))}
    </>
  );
}

export default function Root({ children }: PropsWithChildren) {
  return (
    <html lang="sv">
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
        <meta name="theme-color" content={colors.white} />
        <meta property="og:site_name" content="Fotbollsliv" />
        <meta property="og:type" content="website" />
        <meta property="og:locale" content="sv_SE" />
        <meta name="twitter:card" content="summary_large_image" />
        {['heading', 'text'].map((name) => (
          <link
            key={name}
            rel="preload"
            href={`/fonts/fotbollsliv-${name}.woff2`}
            as="font"
            type="font/woff2"
            crossOrigin="anonymous"
          />
        ))}
        <style dangerouslySetInnerHTML={{ __html: STYLE }} />
      </head>
      <body>
        {children}
        <PageData />
      </body>
    </html>
  );
}
