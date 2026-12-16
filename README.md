# Gumshoe News Radio — Harry's private podcast feed

Feed: https://hsverdlove.github.io/gumshoe-news/feed.xml  (GitHub Pages, repo hsverdlove/gumshoe-news, branch main)

## One command
```
cd /workspace/newsfeed && export PATH=$HOME/.local/bin:$PATH
python3 make_bulletin.py --edition drive --minutes 20 --date 2026-10-15 --publish
```
This renders `bulletins/<date>-<edition>/script.txt` into ONE MP3 with ID3 CHAP/CTOC chapters
(`episodes/<date>-<edition>.mp3`) plus Podcasting 2.0 chapters JSON, prunes bulletins older than 24h
(newest always kept; audio deleted), rebuilds `feed.xml` (newest on top, new GUID + `?v=` cache-buster each build),
commits as hsverdlove, pushes, waits for Pages, and prints HTTP codes for the feed, MP3s and chapter files.
Re-running the same date+edition replaces that episode. Takes ~5 min for 20 min of audio (edge-tts is network-bound).
Options: `--feed-only` (no render), `--keep-hours N`, `--script PATH`. Omit `--publish` to build locally only.

## Scheduled morning refresh (e.g. 9:00 AM ET)
1. Gather fresh facts (never invent; source everything):
   - US/world: x namespace `search_news` (query "news", max_age_hours 12) + WebSearch to verify (AP, Reuters, WSJ...).
   - Markets: futures/pre-market, prior close (indexes, sectors, 2y/10y, DXY, oil, gold, BTC), today's earnings & data.
   - Tech, AI, cyber (BleepingComputer, The Hacker News, CISA), local (place chosen by the --local-place helper, see Local news location; londonderrytimes.net, londonderryhistory.org, town site), one uplifting story, 1-2 verified factoids.
   - X feed: user-X `get_users_me` -> `get_users_timeline` (id 1286417251, exclude retweets,replies, max_results 100, page with pagination_token to cover 12-24h).
2. Copy last script to `bulletins/<date>-<edition>/script.txt` and rewrite every section. Keep `@weather` (auto-filled live from NWS using the private location).
3. Run the one command above with `--publish`. Verify: `ffprobe -v error -show_chapters episodes/<slug>.mp3`.

Editorial rules: neutral own-words summaries; for slanted/accusatory items give the facts plus the strongest counter-view; flag unverified claims;
say X handles naturally ("Mike Lee posted"); no story repeated across sections; skip anything stale.

X feed segment rules (privacy): NO political posts in "From Your X Feed" — politics belongs in US/International, with both sides.
Tech, business, science, culture, sports, fun posts are fine, with handles. The X `> source:` line must list ONLY the
handles of posts that actually aired (never the full fetched list), so the follow list isn't exposed.

## Weather
The first bulletin of each day (scheduled or on-demand) includes the full 7-day forecast; later same-day bulletins cover only current conditions through the next 24 hours.
Wind is mentioned only when a forecasted speed is 20 miles an hour or higher, including a range or gusts that reach 20. If wind is below 20, omit it entirely from both the rest-of-today and 7-day forecasts. `make_bulletin.py` strips those lighter-wind phrases from the NWS text automatically (wind chill is left alone).

## Voices
Only two voices are used: Ava (en-US-AvaMultilingualNeural, +0%) anchors, and Andrew (en-US-AndrewMultilingualNeural) reads the business and tech desk.
Harry never wants to hear any other voice (Dec 15, 2026). Andrew's lines retry en-US-AndrewMultilingualNeural up to 5 times with backoff (5, 10, 20, 40 s).
If all 5 fail, the line falls back to Ava (en-US-AvaMultilingualNeural, +0%), and the run log gets a line starting "WARNING: Andrew voice failed".
Ava's lines simply retry (up to 6 times). Non-Multilingual "Neural" voices are never used, and an unknown voice tag in a script is read by Ava.
Every line logs the voice that actually rendered it, e.g. "voice: [andrew] chapter 4 (Markets) line 2 rendered as en-US-AndrewMultilingualNeural, attempt 1".
Check a run with: grep -E '^(voice|WARNING)' run-<...>.log . test_gumshoe_rules.py asserts that the banned voice appears nowhere in the code, README or feed builder.


### Weather wording (broadcast style, Dec 15, 2026)
@weather is generated in code by nws_weather() / build_weather_text() from the NWS period and hourly forecasts, so the style is enforced in code:
- "Right now it's about N degrees and <condition>." Current conditions are stated once; the next few hours are not listed one by one.
- Each period (Tonight, Wednesday, Wednesday Night...) states its conditions once. A change within the period is mentioned only when it is significant:
  rain, snow or storms starting or ending, a precipitation chance of about 30% or more appearing or ending (NWS "slight chance" is about 20% and is dropped),
  or a flip between the clear/sunny family and the cloudy family. Sunny, mostly sunny, partly sunny, clear and mostly clear are one family;
  partly cloudy, mostly cloudy, cloudy and overcast are another. Shifts within a family are not mentioned.
  Example: "Tonight, a chance of rain showers before 8pm, then mostly cloudy, with a low around 37."
  A plain "Cloudy" after steady or likely rain is left out, because it is not a change.
- Precipitation amounts ("New rainfall amounts...") and "Chance of precipitation is N%" lines are left out to keep it tight. Wind follows the 20 mph rule; wind chill is kept.
- The 7-day outlook ("Looking further ahead.") is one short phrase per day, and consecutive dry days in the same sky family with highs within 6 degrees are grouped:
  "Thursday through Sunday, sunny, with highs from 49 to 54." Days with wind of 20 mph or more, or with precipitation, are never grouped.
- Preview without rendering or touching the first-of-day stamp: python3 make_bulletin.py --weather 24h  or  --weather full  (--weather auto follows the stamp).
If a script ever writes weather by hand instead of @weather, follow the same style.

## Location & privacy
- Precise coordinates live ONLY in `/workspace/newsfeed-private/location.json` (outside the repo; override with env
  `GUMSHOE_PRIVATE_LOC`): `{"lat","lon","place":"City, ST","country":"US","updated_at"}`. The iPhone webhook writes there.
- A saved location older than 24h is still Harry's last known real location: weather uses it as-is (logged as older than 24h), never Londonderry (Dec 16, 2026). make_bulletin.py falls back to Londonderry, NH (town-center coordinates) only if the file is missing or unreadable.
- The repo's `location.json` holds only `{"place":"City, ST","updated_at"}`. Published output never contains coordinates;
  weather sources read "NWS forecast for City, ST", and build_feed refuses to write a feed.xml containing a lat,lon pair.
- Out of country (country != "US" or coords outside the US): public place is "", and the Weather and Local News & Events
  chapters are dropped (combined "Open & Weather" becomes "Open"; @weather lines and weather sources removed), so audio,
  ID3 chapters, chapters JSON and description stay consistent. Write scripts so the open doesn't reference weather/local then.
  Test: `python3 make_bulletin.py --date D --edition E --dry-run --abroad` (no audio, no publish).
- run-*.log files are gitignored (kept locally only).

## Local news location
Weather always follows Harry's real current location. The Local News & Events section does not always: use the place printed by

    cd /workspace/newsfeed && python3 make_bulletin.py --local-place

which prints JSON {"place", "reason", "current", "abroad"}. Use "place" for local news (and say that place on air). "place" is the current city only if:
1. it is one of Harry's home bases: Londonderry NH, York ME, Juno Beach FL; or
2. the private daily history shows he was in that same city on the previous calendar day too (2nd+ consecutive day; compared by city and state, not coordinates); or
3. it is a major city: New York (including the boroughs Brooklyn, Queens, the Bronx, Staten Island and Manhattan, all treated as New York), San Francisco,
   Los Angeles, Chicago, Boston, Washington DC, Seattle, Miami, Philadelphia, Atlanta, Houston, Dallas, Austin, Denver, Las Vegas, San Diego, Paris, London, Rome, Tokyo.
Otherwise "place" is Londonderry, NH, so local news skips places he only drives through in the RV. Abroad, "place" is "" and the local section is dropped as before.
The helper keeps /workspace/newsfeed-private/location_history.json (city/state per date, no coordinates). It fills missing dates from the git history of the
public location.json (place only) and records today's city from the private location file. The logic is local_news_place() in make_bulletin.py.
Example, Dec 15, 2026 (Lumberton NC today, Fredericksburg VA yesterday): Londonderry, NH.

## script.txt format
```
# title: Thursday Drive Edition, Oct 15
# description: one-paragraph episode summary
## Chapter Title | sting=weather          <- new chapter + its music sting
[ava] Line spoken by Ava (en-US-AvaMultilingualNeural, rate +0%)
[andrew] Line spoken by Andrew (en-US-AndrewMultilingualNeural). Only [ava] and [andrew] are used; any other tag is read by Ava.
@weather                                   <- auto NWS forecast for the private location
> source: Outlet, headline (goes into the episode description)
// comment
```
Stings (self-synthesized with ffmpeg, no licensing): open, weather, us, world, markets, tech, ai, cyber, x, local, feel, factoid, close.

Files: make_bulletin.py (pipeline), build_feed.py (legacy shim -> --feed-only), episodes.json (feed registry),
episodes/ (MP3 + chapters JSON), bulletins/ (scripts), location.json (public: city/state only), cover.jpg, index.html.
Tests: python3 test_speakable.py and python3 test_gumshoe_rules.py.
Requires: ffmpeg, edge-tts (`pip install --break-system-packages edge-tts`), gh/git logged in as hsverdlove.

## Pronunciation
The tts() step respells tricky names before synthesis (PRONUNCIATIONS in make_bulletin.py). Anthropic is respelled "An-thropic" (o as in hoppy) and robotaxi as "robo-taxi" (row-bow-taxi), including in any longer name containing it. Add new fixes there, not in scripts. Stress caps in those respellings (like HEG-seth) are lowercased at load time (heg-seth) so the voice says a word instead of spelling the stressed syllable.

`speakable()` also cleans text before synthesis so pauses stay natural:
- 2-4 letter initialisms written with dots or spaces (U.S., U.S.A., F.B.I., F B I, D.O.J.) are compacted to US, USA, FBI, DOJ. That is the fastest rendering in edge-tts; word-acronyms like NATO, NASA, and OPEC stay words, and the pronoun "us" is left alone.
- Newlines inside a paragraph are joined to spaces (a newline mid-sentence was adding about half a second of silence).
- City, ST patterns drop the comma and spell out the state ("York, ME" -> "York Maine"; "Londonderry, NH" -> "Londonderry New Hampshire"). Short simple lists drop list commas ("apples, oranges, and pears" -> "apples oranges and pears"). Commas that separate real clauses are kept.
