import type { PropsWithChildren } from 'react';
import pages from '../data/pages.json';
import { API_BASE } from '../lib/config';
import { answersOfThisPage, setAnswers } from '../lib/pageData';
import { colors, FONTS, PAGE_PADDING } from '../lib/theme';

// The HTML around every page on the site. It runs only when the site is built, never in a browser.

setAnswers(pages);

const LATIN =
  'U+D,U+20-7E,U+A0-FF,U+131,U+152-153,U+2BC,U+2C6,U+2DA,U+2DC,U+300-304,U+308-30A,U+2009,U+2013-2014,U+2018-201A,' +
  'U+201C-201E,U+2022,U+2026,U+2032-2033,U+2039-203A,U+2044,U+20AC,U+2122,U+2212,U+2215';
const OTHER_LETTERS = 'U+100-130,U+134-148,U+14A-151,U+154-17E,U+18F,U+192,U+218-21B,U+1E80-1E85,U+1E9E,U+1EF2-1EF9';

// The rules begin with #root to be stronger than those from React Native, which come after them
const STYLE = `
@font-face{font-family:'Familjen Grotesk';src:url(/fonts/familjen-grotesk.woff2) format('woff2');font-weight:400 700;font-display:swap;unicode-range:${LATIN}}
@font-face{font-family:'Familjen Grotesk';src:url(/fonts/familjen-grotesk-ext.woff2) format('woff2');font-weight:400 700;font-display:swap;unicode-range:${OTHER_LETTERS}}
/* As wide and high as the real font, so that nothing moves when that has loaded */
@font-face{font-family:'Familjen reserv';src:local('Arial'),local('Liberation Sans'),local('Roboto');size-adjust:95%;ascent-override:108%;descent-override:24%;line-gap-override:0%}
html{color-scheme:light}
body{margin:0;background:${colors.white};color:${colors.ink};font-family:${FONTS};-webkit-font-smoothing:antialiased}
#root{display:flex;flex-direction:column;min-height:100vh;min-height:100dvh}
#root :focus-visible{outline:3px solid #2f7de1;outline-offset:2px}
#root input:focus-visible{outline:none}
#root .field:focus-within{outline:3px solid #2f7de1;outline-offset:2px}
.skip{position:absolute;left:-999px;top:8px;z-index:20;padding:12px 16px;background:${colors.white};color:${colors.ink}}
.skip:focus{left:8px}
.season{appearance:none;box-sizing:border-box;min-height:44px;margin:0;border:0;border-radius:8px;padding:11px 22px 9px 8px;color:${colors.muted};font:500 16px/1.35 ${FONTS};background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20' fill='none' stroke='%2355606d' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M5 7.5l5 5 5-5'/%3E%3C/svg%3E") right 2px center/16px no-repeat}
#root .page{box-sizing:border-box;width:100%;max-width:1280px;margin-inline:auto;padding-inline:${PAGE_PADDING}px}
#root .header{min-height:56px;justify-content:space-between}
/* The end of the page is below the screen, so that it does not move when something arrives from the server */
#root .main{padding-top:12px;min-height:calc(100vh - 56px)}
#root .bleed{margin-inline:-${PAGE_PADDING}px}
#root .bottom{position:fixed;inset:auto 0 0;padding-bottom:env(safe-area-inset-bottom)}
#root .footer{padding-bottom:calc(90px + env(safe-area-inset-bottom))}
#root .title{font-size:min(36px,8.8vw);line-height:1.08}
#root .wide,#root .wide-text{display:none}
#root .sticky{position:sticky;top:0;z-index:2}
/* A link that covers all of the row it is in */
#root .stretched,#root .cell{position:static}
#root .cell{z-index:1}
#root .stretched::after{content:'';position:absolute;inset:0}
/* Stay in the same place when other teams are chosen, instead of following one of them */
#root [role=table]{overflow-anchor:none}
#root .scarf{margin-top:-12px}
#root .over{top:calc(10px + env(safe-area-inset-top))}
#root .team{gap:20px}
#root .team-title{font-size:27px;line-height:1.18}
@media (max-width:899.98px){#root:has(.over) .header{display:none}}
@media (min-width:600px) and (max-width:899.98px){#root .scarf{width:390px;align-self:center;margin-inline:0}}
@media (hover:hover){
#root a:hover .hover{text-decoration:underline}
#root .row:hover{background:${colors.surface}}
#root .pull{transition:transform .25s;transform-origin:top}
#root .pull:hover{transform:scaleY(1.025)}
}
@media (min-width:900px){
#root .wide{display:flex}
#root .wide-text{display:inline}
#root .narrow,#root .narrow-text{display:none}
#root .page{padding-inline:40px}
#root .header{min-height:76px}
#root .main{padding-top:28px}
#root .bleed{margin-inline:0}
#root .footer{padding-bottom:40px}
#root .title{font-size:50px;line-height:1.04}
#root .columns{flex-direction:row;align-items:flex-start;gap:56px}
#root .columns>*{flex:1 1 0%}
#root .lead>:first-child{flex-grow:1.7}
#root .spread{flex-direction:row;align-items:center;gap:16px}
#root .spread>*{flex:1 1 0%}
#root .tools{flex-direction:row;align-items:center;gap:24px}
#root .tools>:first-child{flex:0 0 400px}
#root .grid{display:grid;grid-template-columns:1fr 1fr;column-gap:56px}
#root .halves{display:block;columns:2;column-gap:56px}
#root .halves>*{break-inside:avoid}
#root .hero{flex-direction:row;gap:48px}
#root .hero-text{width:290px;padding-top:36px}
#root .under{white-space:nowrap;margin-inline:-10px}
#root .late{order:1}
#root .text{width:100%;max-width:640px}
#root .form{max-width:420px}
#root .small{width:40px}
#root .points{width:72px}
#root .scarf{position:sticky;top:0;margin-top:-8px}
#root .team{gap:64px}
#root .team>:first-child{flex:0 0 390px}
#root .team-title{font-size:42px;line-height:1.1}
}
@media (prefers-reduced-motion:reduce){#root .pull{transition:none}}
@media print{#root .bottom,#root .header{display:none}}
`.replace(/\/\*.*?\*\/|\n/g, '');

// Visits to test addresses must not end up in the statistics
const ANALYTICS = `
if(location.hostname.endsWith('fotbollsliv.com')){
var s=document.createElement('script');s.async=true;s.src='https://www.googletagmanager.com/gtag/js?id=G-YF6Y4F8S4R';document.head.appendChild(s);
window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}
gtag('js',new Date());gtag('config','G-YF6Y4F8S4R');
}`;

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
        <link rel="preload" href="/fonts/familjen-grotesk.woff2" as="font" type="font/woff2" crossOrigin="anonymous" />
        <style dangerouslySetInnerHTML={{ __html: STYLE }} />
        <script dangerouslySetInnerHTML={{ __html: ANALYTICS }} />
      </head>
      <body>
        {children}
        <PageData />
      </body>
    </html>
  );
}
