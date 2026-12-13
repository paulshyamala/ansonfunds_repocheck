# ContentSkills

Make short vertical videos with your AI agent, and review them in a web app. Your agent writes a storyboard and sends
you a link; you watch the live preview, leave notes, and approve; the video is made for you. Plus the writing skills:
brand brief, post writer, grader, hooks, repurpose and scheduling.

![100 looks from one take: effects, themes, filters, captions, text, 3D, charts, app UI, transitions and finished reels](gallery/showcase/showcase-16x9.jpg)

<table>
<tr>
<td><video src="https://github.com/user-attachments/assets/149e3696-3a25-4556-acd2-c43e0c1fb3ca" controls></video></td>
<td><video src="https://github.com/user-attachments/assets/f262ba4e-1462-467f-b69c-c5422015d6f6" controls></video></td>
<td><video src="https://github.com/user-attachments/assets/91ab3a73-bae9-485a-a6c3-ada4370a9d89" controls></video></td>
</tr>
<tr>
<td>One raw take, edited by Claude</td>
<td>20 effects from the library</td>
<td>Faceless: a script, a free voice and a narrator</td>
</tr>
</table>

Everything is in this repository: the library (themes, pieces, effects, transitions and sounds), the pipeline that
makes the video, the storyboard format and its checks, the templates and the skills, with a web app and a server your
agent connects to. It runs on your own computer; nothing is uploaded anywhere.

## Install

Officially supported: Claude Code, ChatGPT desktop, ChatGPT Codex, Cursor, Gemini CLI and GitHub Copilot. It works with
any other AI agent too.

To install it, just tell your AI agent:

```text
setup https://github.com/blotato/contentskills
```

It downloads this folder, checks what is installed, sets everything up, starts it, connects itself, and tells you when
to open `http://localhost:3000`. You do not type any commands. There is no account to create and nothing to sign in to:
it runs on your computer.

Already have the folder? Open it in your agent and say `set me up`.

**Lite install** (about 1 GB instead of about 2.5 GB), for videos from a topic or script in the built-in voice. It
leaves out the gallery and example videos and the tools for editing your own clips or using your own voice recording; a
normal setup adds them later:

```text
setup lite https://github.com/blotato/contentskills
```

As a Claude Code plugin: `/plugin marketplace add blotato/contentskills`, then
`/plugin install contentskills --marketplace blotato/contentskills`, then say `set up contentskills`.

**Requirements**

| Tool | Version | Used for |
| --- | --- | --- |
| [Node.js](https://nodejs.org) | 22 or newer | Everything here |
| [FFmpeg](https://ffmpeg.org) | any recent | Cutting, combining and checking videos |
| [uv](https://docs.astral.sh/uv/) | any recent | The Python environments for the local voice and transcription |

Setup checks for all three and says exactly how to install what is missing. To install them yourself, see
[Windows, macOS and Linux](docs/GUIDE.md#windows-macos-and-linux) in the guide.

**Optional**

| Tool | Used for | Install |
| --- | --- | --- |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Downloading a reference video from a public link, for "reverse engineer this reel" and "copy this style". Not needed when you drop the video file into the chat, which always works. Links that need a sign-in (most Instagram and TikTok links) fail even with it: save the video and drop the file instead. | macOS `brew install yt-dlp`, Windows `winget install yt-dlp.yt-dlp`, Linux `uv tool install yt-dlp` |

Setup tells you if it is missing and carries on without it.

> [!TIP]
> **That is all you need. You do not set up Supabase, Redis or Docker, and you do not create any account or key.**
> On your own computer the database, the file storage and the job queue are built in: your videos and settings are
> kept in the `.data/` folder here. Supabase and Redis are only for hosting ContentSkills for other people: see
> [Host it or make it your own](#host-it-or-make-it-your-own).

> [!NOTE]
> Until setup has run, the videos in `gallery/` and `examples/` are small Git LFS placeholder files and will not play.
> You do not need git-lfs installed: setup downloads the real files.

Without an AI agent, run these in the folder instead:

```text
npm run setup
npm start
```

`npm start` runs everything in one window and prints the address to open and the one line that connects an agent.

## How to use it

1. Ask your agent for a video: "make a 30-second video about …", or give it a clip of yourself talking.
2. It writes a storyboard and sends you a link. Watch the live preview, leave notes on anything you want changed.
3. Press **Approve and make the video**. Only you can; your agent cannot approve for you.
4. Watch the video on the same page, leave notes, and your agent re-makes just the parts you asked about.

Give your agent a file's path, or drag the video into the chat, when a prompt needs one.

| To | Say |
| --- | --- |
| Write a script | `write a 30-second script about Claude Code` |
| Make a video | `make a faceless video on this topic: Claude Code` |
| Narrate it yourself | `add my voiceover to this video: ~/Downloads/voiceover.m4a` |
| Edit a video | `edit this video: ~/Downloads/take1.mov` |
| Edit a video in a style you like | `edit this video in the style of ~/Downloads/reel.mp4` (or paste a public reel link) |
| Add an effect | `add the spatial windows effect behind me` |
| Pick a whole look | `make it in the gta6 theme` |
| Plan a week of posts and carousels | `plan my week` or `create a carousel style from these screenshots` |
| Open the web app | `open my studio` |
| Post to social media | `post this video to Instagram and TikTok` (through [Blotato](https://www.blotato.com)) |

> [!IMPORTANT]
> **Your videos live in the web app: http://localhost:3000**
>
> Open it in your web browser (Chrome, Safari or any other). It shows every video you have made, the storyboards
> waiting for your approval, the full library and the gallery. If the page does not load, say **"open my studio"** and
> your agent starts it again and gives you the link.

After the video is made, you can still change it. Pause anywhere and type what you want changed.

Press **Add screenshot** and your agent can "see" the moment you paused on. No more copy pasting screenshots into your
terminal or agent :)

Press **Fix now** on a note and keep reviewing while your agent works on it.

This all runs on your own computer, using any AI agent and only its tokens. There are no expensive "credits".

Your own themes, music, your name and handle and your voice settings are under **Library** and **Connect and
settings**; your week of posts and carousels is under **Brand Studio**.

The full guide, with more prompts, is [docs/GUIDE.md](docs/GUIDE.md). The storyboard reference your agent works from is
[docs/REFERENCE.md](docs/REFERENCE.md); the playbooks it follows are in [skills/](skills/).

## What's included

**Themes**

| Preview | Theme | Look |
| --- | --- | --- |
| <img src="docs/readme/themes/modern.jpg" width="110" alt="modern"> | `modern` | Fast editorial opener: charcoal canvas, full-bleed vertical pictures, bold type, colour from the footage. |
| <img src="docs/readme/themes/tech.jpg" width="110" alt="tech"> | `tech` | Rounded, glowing editorial style: frosted dark glass cards with large radii, a soft accent glow that fades in, big tabular numerals with a small dim unit, tracked mono labels, and springy eased motion that settles. Colours and fonts live in this file. |
| <img src="docs/readme/themes/collage.jpg" width="110" alt="collage"> | `collage` | Hand-made magazine collage: ransom-note letters on torn paper tiles, tape, hand-drawn arrows and circles, cream, kraft and ink with tomato, sun, sky and pink. Snappy overshoot on a stepped 12 fps clock. 44 text pieces, 20 overlays, 12 charts, 4 paper 3D scenes, 12 lottie marks, 10 transitions and 15 picture effects (incl. text behind the head). |
| <img src="docs/readme/themes/newsprint.jpg" width="110" alt="newsprint"> | `newsprint` | Paper look, faceless or on footage: warm paper with grain, one signal red, a mono header strip and a grotesk headline with a red italic-serif key word, springy white cards (phones, receipts, calendars, polls), rubber stamps and red marker circles. 19 text pieces, 34 overlays, 14 transitions and 26 picture effects. |
| <img src="docs/readme/themes/phosphor.jpg" width="110" alt="phosphor"> | `phosphor` | Night terminal look, faceless or on footage: near-black ground with a dot grid and scanlines, one acid-lime accent, typed headlines with a block cursor, outline line art, mono readouts, flicker-in and CRT exits. 19 text pieces, 34 overlays, 14 transitions and 26 picture effects. |
| <img src="docs/readme/themes/minimal.jpg" width="110" alt="minimal"> | `minimal` | Quiet product-launch explainer: one object centred on a near-black canvas, one line of text. |
| <img src="docs/readme/themes/gta6.jpg" width="110" alt="gta6"> | `gta6` | Comic-panel coastal sunset: angled panels, pink-to-orange skies, inked outlines. |
| <img src="docs/readme/themes/editorial.jpg" width="110" alt="editorial"> | `editorial` (default) | Merlot and cream talking-head reel look: loud grotesk stacks, one huge serif word behind the head, an italic payoff with a single gold word, tight merlot caption boxes. |
| <img src="docs/readme/themes/glass.jpg" width="110" alt="glass"> | `glass` | Frosted glass for fast, professional edits: milky or smoked glass cards with big rounded corners. |
| <img src="docs/readme/themes/fashion.jpg" width="110" alt="fashion"> | `fashion` | Fashion film: the footage carries everything, one short white word at a time. |
| <img src="docs/readme/themes/futuristic.jpg" width="110" alt="futuristic"> | `futuristic` | Sci-fi interface: thin glowing line-work, notched frames, corner brackets, mono readouts in cyan. |
| <img src="docs/readme/themes/comic.jpg" width="110" alt="comic"> | `comic` | Print comic: flat primary colours, halftone dots, thick ink, bursts and speech balloons. |
| <img src="docs/readme/themes/lifestyle.jpg" width="110" alt="lifestyle"> | `lifestyle` | Bright and airy: mint-cream paper, warm ink, one fresh green, handwriting accents. |
| <img src="docs/readme/themes/historical.jpg" width="110" alt="historical"> | `historical` | Archive documentary: black-and-white photographs on torn paper, maps and timelines, old-film wear. |
| <img src="docs/readme/themes/grunge.jpg" width="110" alt="grunge"> | `grunge` | Photocopied street poster: soot black and bone paper, torn edges, tape, stamps, marker scribbles. |
| <img src="docs/readme/themes/horror.jpg" width="110" alt="horror"> | `horror` | Horror title sequence: near-black slate, bone-white condensed capitals, grain and flicker. |
| <img src="docs/readme/themes/lines-of-light.jpg" width="110" alt="lines-of-light"> | `lines-of-light` | Thin neon lines on near-black and deep teal haze, each with a red and blue echo. |
| <img src="docs/readme/themes/psychedelic.jpg" width="110" alt="psychedelic"> | `psychedelic` | UV blacklight poster: AI-painted space sky and mushroom forest, dark navy letters with a neon cyan rim and magenta glow. |
| <img src="docs/readme/themes/chalkboard.jpg" width="110" alt="chalkboard"> | `chalkboard` | Classroom blackboard: green slate, handwritten white chalk with yellow for emphasis, taped printouts marked up in chalk. |

`blank` is a plain starting point for a theme of your own: press **New theme** on the **Library** page, or ask your
agent ("make me a theme from minimal with my colours and the Sora font").

**Effects**

| Preview | Effect | What it does |
| --- | --- | --- |
| <img src="docs/readme/effects/gta6_poster.jpg" width="110" alt="gta6_poster"> | `gta6_poster` | Turns you into a game-cover poster with the hook in bold type, then snaps back to live. |
| <img src="docs/readme/effects/text_behind_slice.jpg" width="110" alt="text_behind_slice"> | `text_behind_slice` | Big title behind you on a colour card; a cut line slices it and the halves slide apart. |
| <img src="docs/readme/effects/reel_flythrough.jpg" width="110" alt="reel_flythrough"> | `reel_flythrough` | The shot shrinks into a card and the camera flies through playing reels. |
| <img src="docs/readme/effects/ai_prompt.jpg" width="110" alt="ai_prompt"> | `ai_prompt` | A chat box above your head types the ask as you say it, then sends it. |
| <img src="docs/readme/effects/edit_preview.jpg" width="110" alt="edit_preview"> | `edit_preview` | The shot shrinks into an "Editing with…" card and plays sped up with a progress line. |
| <img src="docs/readme/effects/raw_vs_edit.jpg" width="110" alt="raw_vs_edit"> | `raw_vs_edit` | Raw and edited cards play the same moment side by side; the edited one grows to full screen. |
| <img src="docs/readme/effects/feed_scroll.jpg" width="110" alt="feed_scroll"> | `feed_scroll` | A phone card above your head swipes through reels, each with its view count. |
| <img src="docs/readme/effects/storyboard_pages.jpg" width="110" alt="storyboard_pages"> | `storyboard_pages` | Storyboard pages above your head, a thumbnail and a line per shot; the pages flip. |
| <img src="docs/readme/effects/insights_zoom.jpg" width="110" alt="insights_zoom"> | `insights_zoom` | A reel-insights card slides in, the numbers count up and the camera pushes into the views. |
| <img src="docs/readme/effects/catalog_grid.jpg" width="110" alt="catalog_grid"> | `catalog_grid` | End card: "Comment KEYWORD" over a numbered grid of reels that fills in tile by tile. |
| <img src="docs/readme/effects/lines_of_light.jpg" width="110" alt="lines_of_light"> | `lines_of_light` | The room goes dark and thin neon lines draw an editing timeline behind you. |
| <img src="docs/readme/effects/spatial-windows.jpg" width="110" alt="spatial-windows"> | `spatial-windows` | Frosted glass windows float in the air around you, some behind you, with live stats and charts. Works in every theme. |
| <img src="docs/readme/effects/composer.jpg" width="110" alt="composer"> | `composer` | Claude app: your clip attached, the slash command typed on the keyboard with autocomplete. |
| <img src="docs/readme/effects/chat.jpg" width="110" alt="chat"> | `chat` | Claude app: your command as a pill, the spinning spark and "Editing with…", then the reply. |
| <img src="docs/readme/effects/greeting.jpg" width="110" alt="greeting"> | `greeting` | Claude app: a new chat where a short message is typed key by key and sent. |
| <img src="docs/readme/effects/prompt.jpg" width="110" alt="prompt"> | `prompt` | Claude app: the composer as a floating card, the prompt typing letter by letter. |
| <img src="docs/readme/effects/worklog.jpg" width="110" alt="worklog"> | `worklog` | Claude at work: a dark card listing the steps of the job, each one lighting up as it finishes. |
| <img src="docs/readme/effects/style-scan.jpg" width="110" alt="style-scan"> | `style-scan` | Claude learning a style: reel covers stream into the spinning spark. |
| <img src="docs/readme/effects/terminal.jpg" width="110" alt="terminal"> | `terminal` | Claude Code in a terminal window: `claude` is typed and the request goes in. |
| <img src="docs/readme/effects/edit-hook.jpg" width="110" alt="edit-hook"> | `edit-hook` | Opening hook: an "editing your video…" status pill above your head, then the title slams in. |
| <img src="docs/readme/effects/agent-rain.jpg" width="110" alt="agent-rain"> | `agent-rain` | Little Claude agents tumble down over the picture. |
| <img src="docs/readme/effects/stamp.jpg" width="110" alt="stamp"> | `stamp` | A small "Edited by Claude" pill on a full-screen result. |
| <img src="docs/readme/effects/endcard.jpg" width="110" alt="endcard"> | `endcard` | Claude answers the comment keyword and a card of results resolves from pixels. |
| <img src="docs/readme/effects/comment-dm.jpg" width="110" alt="comment-dm"> | `comment-dm` | Instagram: a viewer comments your keyword, then your auto-DM arrives. |
| <img src="docs/readme/effects/dm-send.jpg" width="110" alt="dm-send"> | `dm-send` | Instagram: a message thread where your outgoing messages pop in one after another. |
| <img src="docs/readme/effects/feed-scroll.jpg" width="110" alt="feed-scroll"> | `feed-scroll` | Instagram: a phone card swipes up through your reels, each with its view count. |
| <img src="docs/readme/effects/insights-zoom.jpg" width="110" alt="insights-zoom"> | `insights-zoom` | Instagram: a reel-insights card with numbers counting up and a highlighted stat. |
| <img src="docs/readme/effects/platform-orbit.jpg" width="110" alt="platform-orbit"> | `platform-orbit` | Nine platform badges spin in a tilted ring around your head. |
| <img src="docs/readme/effects/strike-checklist.jpg" width="110" alt="strike-checklist"> | `strike-checklist` | Big uppercase items above your head, each crossed out in red on its cue. |
| <img src="docs/readme/effects/app-strike.jpg" width="110" alt="app-strike"> | `app-strike` | Editing-app tiles pop in and get red crosses. |
| <img src="docs/readme/effects/screen-scroll.jpg" width="110" alt="screen-scroll"> | `screen-scroll` | A browser window scrolls down a tall screenshot with a cursor, like a screen recording. |
| <img src="docs/readme/effects/proof-deck.jpg" width="110" alt="proof-deck"> | `proof-deck` | Stills from the finished edit are dealt like tilted cards behind you. |
| <img src="docs/readme/effects/edit-looks.jpg" width="110" alt="edit looks"> | `myth_marker`, `poll_glass` and 28 more | Thirty designed edit effects: a huge word behind your head and a card, chart or panel under your face (a myth slashed, a poll, a streak grid, a split-flap countdown, a podcast player, a chalk cheat sheet), every piece entering with overshoot. Ask for one by name with `/make-video`, like the other edit effects ("put the poll look at 4 seconds"). |
| <img src="docs/readme/effects/backdrop.jpg" width="110" alt="backdrop"> | `backdrop` | An accent-colour background with soft top-light and a drifting grid. |

**Everything else**

| | |
| --- | --- |
| **Light and filters** | cop_lights, cel_shade, color_grade, light_neon, light_golden_hour, halation |
| **Captions** | slam-word, panel-pop, heavy, one-word, letter-stagger, top-line |
| **Text** | headline-slam, marquee-wall, quote-card, countdown, end-card |
| **3D** | coin-spin, cash-rain, palm-horizon, sunset-drive, frame-corridor, panel-ring |
| **Charts** | bar-chart, donut, big-number, ranking, funnel, line-chart |
| **Transitions** | page_turn, ink_swipe, zoom_through, swing_doors, tile_flip |
| **Sounds** | 29 sound effects, all synthesized |
| **Pipeline** | Cut, find your face, plan, render, check. Local voice and transcription, so the default path costs nothing. |
| **Your style** | Your colours, fonts and captions, remembered for every next video. |
| **Writing and posting** | content-coach, brand-brief, post-writer, post-grader, viral-hooks, repurpose, post-scheduler, personal-brand-os |

Browse it all playing live on the **Library** page of the web app. The **Gallery** page shows finished videos.

## Host it or make it your own

For developers. Nobody needs this section to make videos.

The same code runs two ways:

| | On your own computer | As a service for other people |
| --- | --- | --- |
| Started with | `npm start` | `npm run dev` on your computer; your own hosting in production |
| Who uses it | One person, no sign-in | Many people, each with an account |
| Database, files and sign-in | Built in, kept in `.data/` | [Supabase](https://supabase.com): Postgres, storage and accounts |
| Job queue | Built in | Redis |
| Making the video | In the same process | Render workers in containers |
| You install | Node, FFmpeg, uv | The same, plus Docker and the Supabase CLI |

**Try the service on your computer.** With Docker running and the [Supabase CLI](https://supabase.com/docs/guides/cli)
installed:

```text
npm run setup -- --stack
npm run dev
```

You do not create a Supabase project or fill in any keys for this. Setup starts a Supabase of your own in Docker and
writes the `.env` file itself; `npm run dev` starts Redis. Then open `http://localhost:3000` and create an account.

**Put it in production.** You bring a Supabase project, a Redis, and somewhere to run four small Node services (the
web app, the API, the server agents connect to and the live preview) and the render workers, which come as a Docker
image. [docs/DEPLOYING.md](docs/DEPLOYING.md) is the step-by-step: the database, sign-in for people and for their
agents, every setting, the worker's sandbox, and how to check it all works.

**Ship it under your own name.** The code is MIT-licensed. The web app's name, colours and fonts, what agents are told
the product is, the themes every user gets and the playbooks are a few files each:
[the same guide lists them](docs/DEPLOYING.md#making-it-your-own). Billing, plans and an admin screen are not built
in.

How the code is organised, the rules it follows and how to test it are in [CONTRIBUTING.md](CONTRIBUTING.md). Agents
working on the code read [AGENTS.md](AGENTS.md).

## License

MIT, see [LICENSE](LICENSE). What it uses from other projects is listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
Fonts, models and other third-party files keep their own licences. The licence covers the code, not the videos you make
with it, and it gives no rights in media you bring yourself.
