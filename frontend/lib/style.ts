import { colors, TEXT_FONTS, WALL_LIGHT } from './theme';

// What depends on the width of the window, and what only a browser has. The rest is in lib/theme.ts and in the components,
// where the measures are those of a phone, since the apps have them too. app/+html.tsx puts this in every page.
//
// Narrow is below 900 pixels, and wide is from there. The rules begin with #root to be stronger than those from React
// Native, which come after them.

// The letters that a page in Swedish needs, and those that a player from somewhere else can have. See scripts/fonts.py.
const SWEDISH =
  'U+20-7E,U+A0,U+A7,U+A9,U+AB,U+B0,U+B4,U+B7,U+BB,U+C0-FF,U+131,U+152-153,U+300-304,U+308-30A,U+2013-2014,U+2018-201D,' +
  'U+2022,U+2026,U+2032-2033,U+20AC,U+2212';
const OTHER_LETTERS = 'U+100-130,U+132-151,U+154-17E,U+18F,U+192,U+218-21B,U+1E80-1E85,U+1E9E,U+1EF2-1EF9';
const NUMBERS = 'U+20,U+25,U+2B-2D,U+30-39,U+A0,U+2212';

const font = (name: string, file: string, weight: string, letters: string) =>
  `@font-face{font-family:'${name}';src:url(/fonts/${file}.woff2) format('woff2');font-weight:${weight};font-display:swap;unicode-range:${letters}}`;

/** As wide and as high as the real font, so that nothing moves when that has arrived */
const standIn = (name: string, weight: string, files: string[], size: number) =>
  `@font-face{font-family:'${name} reserv';src:${files.map((file) => `local('${file}')`).join(',')};font-weight:${weight};` +
  `size-adjust:${size}%;ascent-override:${(10900 / size).toFixed(1)}%;descent-override:${(3200 / size).toFixed(1)}%;line-gap-override:0%}`;

const REGULAR = ['Arial', 'Liberation Sans', 'Roboto'];
const BOLD = ['Arial Bold', 'Arial-BoldMT', 'Liberation Sans Bold', 'Roboto Bold'];

const DOWN_ARROW =
  `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 8'%3E%3Cpath d='m1.5 1.5 4.5 4.5 4.5-4.5' ` +
  `fill='none' stroke='%23${colors.ink.slice(1)}' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E")`;

/** From the edge of the window to where the text begins, on a wall that goes all the way out */
const EDGE = 'max(40px,50% - 640px)';

export const STYLE = `
${font('Fotbollsliv text', 'fotbollsliv-text', '400 800', SWEDISH)}
${font('Fotbollsliv text', 'fotbollsliv-text-more', '400 800', OTHER_LETTERS)}
${font('Fotbollsliv heading', 'fotbollsliv-heading', '900', SWEDISH)}
${font('Fotbollsliv heading', 'fotbollsliv-heading-more', '900', OTHER_LETTERS)}
${font('Fotbollsliv numbers', 'fotbollsliv-numbers', '550', NUMBERS)}
${standIn('Fotbollsliv text', '400 599', REGULAR, 104)}
${standIn('Fotbollsliv text', '600 800', BOLD, 102.5)}
${standIn('Fotbollsliv heading', '900', BOLD, 76.4)}

html{color-scheme:light;-webkit-text-size-adjust:100%;text-size-adjust:100%}
body{margin:0;overflow-x:clip;background:${colors.white};color:${colors.ink};font-family:${TEXT_FONTS};-webkit-font-smoothing:antialiased}
#root{position:relative;display:flex;flex-direction:column;min-height:100vh;min-height:100dvh}
#root a{color:inherit;text-underline-offset:3px}
#root :focus-visible{outline:3px solid ${colors.ink};outline-offset:3px}
#root :is(.on-dark,.footer) :focus-visible{outline-color:${colors.white}}
#root a.wall:focus-visible{outline-offset:-6px;outline-color:${colors.ink}}
#root a.on-dark:focus-visible{outline-color:${colors.white}}
#root :is(input,textarea,[role=region]):focus-visible{outline:none}
#root .field:focus-within{box-shadow:0 0 0 3px rgba(20,22,26,.28)}
#root .form-field:focus{border-color:${colors.ink};box-shadow:0 0 0 3px rgba(20,22,26,.28)}
.skip{position:absolute;z-index:80;left:12px;top:-80px;padding:12px 18px;border-radius:22px;background:${colors.white};font-weight:700}
.skip:focus{top:10px}
.spoken,#root .spoken{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
#root .balance{text-wrap:balance}
#root .paragraph,#root .intro{text-wrap:pretty}
#root .underlined{text-decoration-line:underline}
#root .text{max-width:640px}

/* The page */
#root .page{width:100%;max-width:1360px;margin-inline:auto;padding-inline:20px}
/* The end of the page is below the screen, so that it does not move when something arrives from the server */
#root .main{min-height:100vh}
#root .still{min-height:0}
#root .padded{padding-top:84px}
#root .bleed{margin-inline:-20px}
#root .wide,#root .wide-text{display:none}

/* Above and below the page */
#root .header{position:absolute;inset:0 0 auto;z-index:6;height:64px;padding:0 12px 0 20px}
#root :is(.brand,.account) *{color:inherit}
#root .brand,#root .account{transition:color .25s}
#root .account-text{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
#root .bottom{position:fixed;inset:auto 0 0;padding-bottom:max(4px,env(safe-area-inset-bottom))}
#root .footer{padding-bottom:116px}
#root .footer-in{display:grid;grid-template-columns:1fr 1fr;gap:26px 20px;width:100%;max-width:1280px;margin-inline:auto}
#root .footer-about{grid-column:1/-1}
#root .notice{position:fixed;z-index:60;left:50%;bottom:88px;transform:translateX(-50%);width:max-content;max-width:calc(100vw - 40px)}
#root .consent{position:fixed;z-index:50;inset:auto 0 0;padding-bottom:max(20px,env(safe-area-inset-bottom))}

/* What can be pressed */
#root :is(.dark-button,.light-button,.white-button){transition:background-color .15s}
#root .chips{scrollbar-width:none}
#root .chips::-webkit-scrollbar{display:none}
.select{appearance:none;box-sizing:border-box;flex:none;field-sizing:content;max-width:260px;min-height:44px;margin:0;padding:0 38px 0 17px;border:0;border-radius:22px;color:${colors.ink};font:650 15px ${TEXT_FONTS};text-overflow:ellipsis;background:${colors.surface} ${DOWN_ARROW} right 16px center/12px 8px no-repeat;cursor:pointer}
.select.plain{padding:0 18px 0 0;border-radius:0;font-weight:700;font-size:14px;text-align:right;background-color:transparent;background-position:right center}
#root .toggle-knob,#root .toggle{transition:background-color .16s,transform .16s}

/* Shirts. What hangs without a wall has a softer shadow. */
.shirt :is(img,canvas){position:absolute;inset:0;width:100%;height:100%}
.shirt .shadow{inset:auto;left:-33%;top:-41.6%;width:166%;height:173.7%;max-width:none}
.free .shirt img{filter:drop-shadow(-7px 12px 10px rgba(20,24,30,.27))}
.room .shirt img{filter:drop-shadow(-3px 5px 4px rgba(20,24,30,.3))}

/* The answers of a search are in front of what comes after */
#root .main :has(.results){z-index:9}

/* The start page. The walls are next to each other, and the rest is in front of them. */
#root .start{height:calc(100svh - 62px);min-height:640px;max-height:900px}
#root .rail{position:absolute;inset:0;display:flex;flex-direction:row;overflow:auto hidden;scroll-snap-type:x mandatory;scrollbar-width:none}
#root .rail::-webkit-scrollbar{display:none}
#root .rail-wall{display:block;position:relative;flex:0 0 100%;height:100%;overflow:hidden;scroll-snap-align:start;scroll-snap-stop:always;text-decoration:none;background-image:${WALL_LIGHT}}
#root .rail-shirt{position:absolute;left:50%;top:53%;transform:translate(-50%,-50%);width:min(103vw,(100svh - 62px)*.535)}
#root .start-title{transition:color .25s}
#root .start .field{border-width:0;box-shadow:0 10px 30px rgba(0,0,0,.22)}
#root .start .field:focus-within{box-shadow:0 0 0 4px ${colors.ink}}
#root .start .results{top:auto;bottom:100%;margin-block:0 8px}
/* What there is to wait for, under the walls */
.note-shirts .shirt img{filter:drop-shadow(-4px 7px 6px rgba(20,24,30,.28))}

/* Lists and tables */
#root .stretched,#root .cell{position:static}
#root .cell{z-index:1}
/* A link that covers all of the row it is in */
#root .stretched::after{content:'';position:absolute;inset:0}
#root .stretched:focus-visible{outline:none}
#root .stretched:focus-visible::after{outline:3px solid ${colors.ink};outline-offset:-3px;border-radius:10px}
#root .sticky{position:sticky;top:0;z-index:3}
/* Stay in the same place when other teams are chosen, instead of following one of them */
#root [role=table]{overflow-anchor:none}
#root .room{display:grid;grid-template-columns:repeat(4,1fr);gap:16px 6px}
#root .podium{display:grid;grid-template-columns:1fr 1fr;gap:22px 12px}
#root .podium>:first-child{grid-column:1/-1}
#root .records{display:grid;grid-template-columns:1fr 1fr;gap:30px 18px}
#root .lockers{display:grid;grid-template-columns:1fr 1fr;gap:26px 10px}
#root .versus{display:grid;grid-template:100%/1fr 1fr}
@keyframes pulse{to{opacity:.45}}
#root .pulse{animation:pulse 1.2s ease-in-out infinite alternate}

@media (hover:hover){
#root :is(a,.result):hover .hover{text-decoration-line:underline}
#root a:hover .hover-heading{text-decoration-line:underline;text-decoration-thickness:3px;text-underline-offset:4px}
#root .table-row:hover .hover{text-decoration-line:underline}
#root .dark-button:hover{background-color:#33373e}
#root .light-button:hover,.select:hover{background-color:#dcdedf}
.select.plain:hover{background-color:transparent}
#root .white-button:hover{background-color:#ececec}
#root .menu-item:hover{background-color:${colors.surface}}
#root .menu-item[aria-current]:hover{background-color:${colors.ink}}
#root .result:hover{background-color:${colors.surface}}
#root .room .shirt{transition:transform .18s}
#root .room a:hover .shirt{transform:translateY(-4px)}
}

@media (max-width:899.98px){
/* The header is on the wall that the page begins with, see Wall.tsx */
#root:has(.white-logo) .brand,#root:has(.white-account) .account,#root .white-logo .start-title{color:${colors.white}}
#root:has(.white-logo) .brand:focus-visible,#root:has(.white-account) .account:focus-visible{outline-color:${colors.white}}
#root .short>:nth-child(n+9){display:none}
}

@media (min-width:560px) and (max-width:899.98px){
#root .room{grid-template-columns:repeat(6,1fr)}
#root .lockers{grid-template-columns:repeat(3,1fr)}
#root .rockets{display:grid;grid-template-columns:1fr 1fr}
#root .rocket{height:190px}
#root .rocket-shirt{width:240px}
#root .records{grid-template-columns:repeat(4,1fr)}
#root .record{font-size:64px}
#root .versus{height:460px}
#root .versus-shirt{width:300px}
}

@media (min-width:560px){
#root .result-names{flex-direction:row;align-items:center;gap:12px}
#root .result-series{margin-left:auto;text-align:right}
}

@media (min-width:900px){
#root .wide{display:flex}
#root .wide-text{display:inline}
#root .narrow,#root .narrow-text{display:none}
#root .page{padding-inline:40px}
#root .padded{padding-top:48px}
#root .bleed{margin-inline:0}
#root .part{padding-top:88px}
#root .title{font-size:88px}
#root .section-title{font-size:48px}
#root .intro{max-width:60ch;font-size:18px}
#root .text .paragraph{font-size:18px}
#root .columns{display:grid;grid-template-columns:minmax(0,1.12fr) minmax(0,1fr);gap:72px;align-items:start}
#root .even{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}

#root .header{position:relative;height:80px;padding:0 ${EDGE}}
#root .account{width:auto;height:44px;padding:0 16px 0 12px;gap:8px}
#root .account-text{position:static;width:auto;height:auto;clip-path:none}
#root .logo{height:40px!important}
#root .footer{margin-top:104px;padding:56px 40px 52px}
#root .footer-in{grid-template-columns:2fr 1fr 1fr 1fr 1fr;gap:40px}
#root .footer-about{grid-column:auto}
#root .footer-title{font-size:24px}
#root .notice{bottom:32px}
#root .consent{inset:auto auto 28px 28px;width:460px;padding:26px;border-radius:22px;box-shadow:0 20px 70px rgba(0,0,0,.34)}

#root .chips{margin-inline:0;overflow:visible}
#root .chips-in{flex-wrap:wrap;padding-inline:0}
#root .tools{display:grid;grid-template-columns:400px auto;justify-content:space-between;align-items:center;gap:14px 20px;margin-top:28px}
#root .tools>.chips{grid-column:1/-1}
#root .tools>.switcher{justify-self:end}

#root .start{height:clamp(620px,100vh - 80px,860px);min-height:0;max-height:none}
#root .rail{left:max(560px,50% - 120px)}
#root .rail-wall{flex-basis:clamp(400px,34vw,520px)}
/* So that the last wall can come all the way to the left too */
#root .rail::after{content:'';flex:0 0 calc(100% - clamp(400px,34vw,520px))}
#root .rail-shirt{top:46%;width:clamp(370px,31.5vw,480px)}
#root .rail-text{left:28px;right:28px;bottom:30px}
#root .rail-name{font-size:42px}
#root .rail-place{font-size:17px}
#root .start-title{left:${EDGE};right:auto;top:56px;width:480px;font-size:112px;line-height:.92}
#root .start-search{left:${EDGE};right:auto;top:432px;bottom:auto;width:440px}
#root .start .field{height:64px;border-width:2px;border-radius:32px;box-shadow:none}
#root .start .field:focus-within{box-shadow:0 0 0 3px rgba(20,22,26,.28)}
#root .start .results{top:100%;bottom:auto;margin-block:8px 0}
#root .start-help{left:${EDGE};top:516px;width:400px}
#root .arrows{left:${EDGE};right:auto;bottom:32px}
#root .arrow{width:56px;height:56px;border-radius:28px;background-color:${colors.surface}}
/* The shirts have the right part of it */
#root .note{justify-content:center;min-height:264px;margin-top:56px;padding:40px calc(min(560px,39vw) + 104px) 40px 48px;border-radius:24px}
#root .note-title{padding-right:0;font-size:clamp(40px,3.9vw,56px)}
#root .note-text{max-width:52ch;margin-top:16px;font-size:18px}
#root .note-shirt{right:48px;top:22px;width:min(400px,32vw)}
#root .note-shirts{position:absolute;right:38px;top:50%;width:min(570px,40vw);margin:0;transform:translateY(-50%)}

#root .rockets{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
#root .rocket{height:300px}
#root .rocket-shirt{width:330px;right:-30px;top:-34px}
#root .rocket-text{left:24px;right:auto;bottom:22px}
#root .rocket-number{font-size:96px}
#root .rocket-name{font-size:20px}
#root .podium{grid-template-columns:2fr 1fr 1fr;gap:20px;align-items:start;margin-top:30px}
#root .podium>:first-child{grid-column:auto}
#root .podium-wall{height:440px;border-radius:24px}
#root .podium-shirt{width:310px;top:58px}
#root .podium-name{margin-top:16px;font-size:34px}
#root .podium-text{font-size:17px}
#root .podium+.tools{margin-top:38px}
#root .podium>:first-child .podium-shirt{width:480px;top:22px}
#root .podium>:first-child .podium-name{font-size:56px}
#root .leader{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.1fr);gap:64px;align-items:start}
#root .leader .podium{grid-template-columns:1fr;margin-top:10px}
#root .leader .podium-wall{height:430px}
#root .top-news{min-height:560px;border-radius:24px}
#root .top-news-shirt{width:470px;right:-40px;top:14px}
#root .top-news-title{font-size:52px}
#root .top-news-source{font-size:17px}
#root .top-news-text{left:28px;right:28px;bottom:26px}
#root .top-news-text .fade{inset:-110px -28px -26px}
#root .columns .top-news{min-height:390px}
#root .columns .top-news-shirt{width:330px;right:-20px;top:-10px}
#root .columns .top-news-title{font-size:38px}
#root .news-title{font-size:20px}
#root .news-item{padding-block:18px}
#root .news-first{display:grid;grid-template-columns:1.25fr 1fr;gap:56px;align-items:start;margin-top:32px}
#root .news-more{display:grid;grid-template-columns:1fr 1fr;column-gap:56px;margin-top:30px;border-top-width:1px}
#root .black{margin-top:96px;padding-block:80px}
#root .black+.page>:first-child{padding-top:96px}
#root .records{grid-template-columns:repeat(4,1fr);gap:32px;margin-top:40px}
#root .record{font-size:136px}
#root .record-text{max-width:20ch;font-size:17px}
#root .record-team{margin-top:10px}
#root .record-name{font-size:18px}
#root .record-shirt{width:50px}
#root .record-sum{max-width:62ch;margin-top:48px;padding-top:26px;font-size:20px}
#root .pair{display:grid;grid-template-columns:1fr 1fr;gap:20px}
#root .big-wall{min-height:640px;border-radius:24px}
#root .big-shirt{width:480px;top:34px}
#root .half-shirt{width:330px;top:60px}
#root .big-title{font-size:56px}
#root .big-text{font-size:18px}
#root .big-wall .wall-text{left:32px;right:32px;bottom:32px}
#root .big-wall .fade{inset:-120px -32px -32px}
#root .room{grid-template-columns:repeat(12,1fr);gap:26px 10px;margin:18px 0 0;padding:36px 32px;border-radius:24px}
#root .counties{grid-template-columns:repeat(7,1fr)}
#root .post-picture{row-gap:18px;margin-bottom:22px;padding:34px 30px;border-radius:24px}

#root .table-row{gap:22px;padding-block:3px}
#root .table-row>*{flex-shrink:0}
#root .column-title{font-size:15px;white-space:nowrap}
#root .number{font:400 16px/1.35 ${TEXT_FONTS};letter-spacing:0}
#root .shirt-column{width:56px}
#root .name-column{flex:0 1 34%}
#root .text-column{flex:1 0 126px}
#root .small-column{width:49px}
#root .matches-column{width:63px}
#root .goals-column{width:60px}
#root .results-column{width:66px}
#root .weighted-column{width:110px}
#root .weighted-column:not(.column-title){font-size:18px}
#root .change-column{width:88px}

#root .team{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,.94fr);align-items:start}
#root .team-wall{position:sticky;top:0;height:calc(100vh - 80px);min-height:620px}
#root .team-shirt{top:47%;transform:translate(-50%,-50%);width:min(46vw,(100vh - 80px)*.8)}
#root .neighbours{left:28px;right:28px;bottom:26px}
#root .team-content{max-width:720px;padding:52px 64px 0}
#root .team-content .title{font-size:88px}
#root .team-content .title.long-title{font-size:56px}
#root .team-content .part{padding-top:60px}
#root .team-content .section-title{font-size:36px}
#root .team-rank{font-size:27px}
#root .actions>*{flex:0 1 auto}
#root .versus{height:min(100vh - 80px,640px);min-height:520px}
#root .versus-shirt{top:28px;width:min(42vw,560px)}
#root .versus-button{left:28px;right:28px;bottom:26px;flex-direction:row}
#root .versus-button .white-button{padding-inline:20px}
#root .versus-name{font-size:16px}
#root .versus>:nth-child(2) .versus-button{justify-content:flex-end}
#root .swap{bottom:50%;transform:translate(-50%,50%);width:60px;height:60px;border-radius:30px}
#root .duel{width:100%;max-width:940px;margin-inline:auto;padding:48px 40px 0}
#root .duel-title{font-size:72px}
#root .duel-search{max-width:480px}
#root .duel-share{align-self:flex-start}
#root .duel-row{padding-top:20px;padding-bottom:40px}
#root .duel-value{font-size:40px}
#root .duel-name{font-size:17px}
#root .duel-bar{height:12px;bottom:18px}
#root .meetings{display:grid;grid-template-columns:1fr 1fr;column-gap:48px}
#root .even .meetings{display:block}
#root .group-top{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:64px;align-items:center}
#root .group-wall{height:480px}
#root .group-shirt{width:410px;top:16px}
#root .position-column{width:40px}
#root .series .name-column{flex:1 1 30%}
#root .derbies{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:20px}

#root .question{display:grid;grid-template-columns:1fr 1fr;gap:60px;align-items:center}
#root .question>.question-shirt{grid-area:1/2;margin-block:0}
#root .question-search{max-width:460px}
#root .lockers{grid-template-columns:repeat(4,1fr);gap:30px 26px;margin:28px 0 0;padding:40px 34px 30px;border-radius:24px}
#root .locker-name{font-size:30px;margin-top:16px}
#root .locker-text{font-size:16px}
#root .counting{display:grid;grid-template-columns:.8fr 1fr;gap:40px;align-items:center;margin-top:34px;padding:40px 56px 40px 40px;border-radius:24px}
#root .counting-shirt{width:min(34vw,440px)}
#root .counting .sum{gap:10px 22px}
#root .counting .sum+.sum{margin-top:28px;padding-top:28px}
#root .counting .sum-number{font-size:84px}
#root .counting .sum-sign{font-size:40px;line-height:84px}
#root .counting .sum-text{font-size:19px;font-weight:700}
#root .counting-text{margin-top:28px;font-size:21px}
#root .mail{font-size:64px}
#root .login{display:grid;grid-template-columns:1fr 1fr}
#root .login-wall{height:calc(100vh - 80px);min-height:640px}
#root .login-shirt{top:50%;transform:translate(-50%,-50%);width:min(40vw,580px)}
#root .login-form{max-width:620px;padding:72px 64px 0}
#root .login-title{font-size:72px}
#root .gone{padding:40px 20px 72px}
#root .gone-shirt{width:480px}
#root .gone-part{border-radius:24px}
}

@media (min-width:900px) and (max-width:1099.98px){
#root .menu-item{padding-inline:11px}
#root .team-content .title{font-size:70px}
#root .team-content{padding-inline:40px}
#root .record{font-size:104px}
#root .table-row{gap:12px}
}
@media (min-width:900px) and (max-width:1279.98px){#root .less{display:none}}

/* A low window, like that of a small laptop */
@media (min-width:900px) and (max-height:760px){
#root .start-title{top:36px;width:400px;font-size:88px}
#root .start-search{top:328px}
#root .start-help{top:408px}
}

@media (prefers-reduced-motion:reduce){#root *,#root ::before,#root ::after{animation:none!important;transition:none!important}}
@media (forced-colors:active){#root :is(.dark-button,.light-button,.white-button),.select{border:1px solid}}
@media print{#root :is(.header,.bottom,.footer,.consent){display:none}}
`.replace(/\/\*.*?\*\/|\n/g, '');
