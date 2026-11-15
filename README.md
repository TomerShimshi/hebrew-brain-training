# hebrew-brain-training · משחקי אימון

Free, ad-free Hebrew brain-training games for people recovering from a
stroke, especially those whose speech was affected (aphasia). They practice
word finding, memory and reaction time:

- **סיימון** – remember and repeat color sequences
- **זיכרון קלפים** – find matching card pairs
- **בניית מילים** – find words hidden inside a word
- **מילים מבולגנות** – unscramble letters into a word, by topic
- **שינוי מילים** – rearrange one word's letters into a new word, from two clues
- **מילה נרדפת** – type the word that means the same
- **הפכים** – type the opposite word (חם → קר)
- **מה המילה?** – type the word that matches a definition

In the last three, the word is typed on an on-screen keyboard into one box
per letter, as a speech therapist suggested -- recalling the word is the
practice. When it won't come, there's a letter hint, a button that shows
four options to tap instead, and one that reveals the word.

The word games have a regular and an advanced level. The app runs in the
browser (phone or computer) as a family app with saved progress per person,
and as a public version where nothing is saved.

## Try it

**👉 https://simon-public.onrender.com**

Free, no ads, no sign-up, nothing to install -- it runs in the browser on a
phone or a computer.

⏳ **The first load can take up to a minute.** The app runs on a free
server that goes to sleep when nobody is using it, and wakes up on the next
visit. After that first load it's quick.

Source code: https://github.com/TomerShimshi/hebrew-brain-training

## Run locally

Needs Python 3.10 or newer.

```
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python main.py          # opens the app in a desktop window
```

Or run it in the browser, the same way the hosted app runs:

```
.venv/bin/uvicorn web:app --port 8000
```

then open http://127.0.0.1:8000. That's the family app (progress saved to
`.local_data/`); to try the public version, where nothing is saved, start
it with `APP_MODE=public` in front.

## Test

```
pytest
```

## Deploy as a web app (Render)

The app can run as a hosted web app instead of an installed Android app, so
updates go live immediately with no reinstalling on the device.

1. Push this repo to GitHub (already set up as the `origin` remote).
2. In the [Render dashboard](https://dashboard.render.com), choose
   **New > Blueprint** and point it at this repo -- it will read
   `render.yaml` and create the web service automatically.
3. Once deployed, Render gives you a URL like
   `https://simon-xxxx.onrender.com` -- that's what to open/bookmark on the
   device that will play the game.

Locally, the same web entrypoint can be run with:

```
uvicorn web:app --host 0.0.0.0 --port 8000
```

### Persistent progress storage (Upstash Redis)

Render's free tier has no persistent disk -- its filesystem resets on every
restart/redeploy, which would otherwise wipe progress history each time the
app is updated. All progress stores go through `src/simon/kv_store.py`,
which uses a free Upstash Redis database when configured, falling back to
local JSON files (in `.local_data/`) for local development.

To set it up:

1. Create a free account at [upstash.com](https://upstash.com) (no credit
   card required) and create a Redis database (any region close to Render's
   is fine -- exact region doesn't matter much for this app's tiny traffic).
2. On the database's page, find the **REST API** section and copy the
   `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN` values.
3. In the Render dashboard, open the `simon` service -> **Environment** ->
   add both as environment variables with those exact names.
4. Redeploy (Render redeploys automatically on the next git push, or use
   **Manual Deploy** in the dashboard to apply the new env vars immediately
   without waiting for a code change).

Without these two environment variables set, the app falls back to local
JSON files automatically -- so `python main.py` and local testing need no
Upstash account at all.

### Public app usage counts (optional)

The public app can keep anonymous totals -- visits, different visitors
and how often they come back, visits that actually started a game, and how
often each game was started -- with no names, addresses or IDs (see
`src/simon/usage_stats.py`). To tell visitors apart, each browser keeps
only the date it was last counted and on how many days it has visited, and
once a day adds one to the count for that day of visiting. The family app
shows them under **ההתקדמות שלי → שימוש באפליקציה הציבורית**.

The counts live in the family's Upstash database (Upstash's free plan
allows one database), but the public service never gets the family keys.
It gets a token for a restricted Redis user that can only add to
`usage:*` counters -- not read or change anything else:

1. In the Upstash console, open the database's **CLI** tab and run:
   ```
   ACL GENTOKEN usage_counter
   ```
   It prints a long token -- call it `TOKEN` below. It is both the new
   user's password and its REST token.
2. Create the restricted user (replace `TOKEN`, keeping the `>` before it):
   ```
   ACL SETUSER usage_counter on >TOKEN resetkeys ~usage:* resetchannels -@all +hincrby
   ```
3. In Render, on **`simon-public` only**, add `USAGE_REDIS_REST_URL` (the
   same URL as the family `UPSTASH_REDIS_REST_URL`) and
   `USAGE_REDIS_REST_TOKEN` (the `TOKEN` from step 1). Never give
   `simon-public` the `UPSTASH_REDIS_REST_*` (family) variables. The
   `simon` service needs nothing new: it reads the counts with its own keys.
4. Redeploy `simon-public`.

Without these variables nothing is counted and the page says so.

## Build the Android App Bundle (.aab)

Requires Docker. First time only, generate a signing keystore (keep it
forever -- losing it means future updates can't be installed over the old one
without uninstalling first):

```
keytool -genkeypair -v -keystore keystore/release.keystore -alias simon \
  -keyalg RSA -keysize 2048 -validity 10000
```

Then build:

```
APK_PASSWORD=yourpassword ./docker/build_aab.sh
```

Output lands at `build/aab/app.aab`, ready to upload to Google Play Console
(Testing → Internal testing → Create new release).

## Word banks and sources

The word games' banks live in `src/simon/data/`. New words are added
deterministically from a real Hebrew dictionary:

- **ויקימילון** (Hebrew Wiktionary, https://he.wiktionary.org), licensed
  [CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/): every new
  word must exist in it, and its clue is written from the dictionary's
  definition. The original definition is stored with each word
  (`"definition"` in the riddle-pair files, `scramble_sources.json` for
  topic words). Some clues are adapted from these definitions, so the app
  credits ויקימילון on its home screen. The synonym and opposite games'
  pairs (`synonyms.json`, `opposites.json`) are only pairs ויקימילון
  itself lists as מילים נרדפות / ניגודים, and every other word it relates
  to either word is kept out of the wrong options.
- **FrequencyWords** (OpenSubtitles Hebrew list): how common a word is,
  which sets its level (regular vs. advanced).

Tooling (offline; downloads go to the git-ignored `scripts/.cache/`):

```
python scripts/find_word_candidates.py           # candidate reports
python scripts/find_word_candidates.py --check   # bank words the dictionary doesn't confirm
python scripts/import_dictionary_pairs.py FILE        # add riddle pairs (validated)
python scripts/import_dictionary_topic_words.py FILE  # add topic words (validated)
python scripts/find_word_candidates.py --relations    # synonym/opposite candidates
python scripts/import_dictionary_relations.py FILE    # add synonym/opposite pairs (validated)
```

## License

- **Code:** [GNU Affero General Public License v3.0](LICENSE) (AGPL-3.0).
  You may use, change and share it; if you run a modified version for
  others -- including as a website -- you must make your modified source
  available to them under the same license.
- **Word banks and clues** (`src/simon/data/*.json`):
  [CC BY-SA 4.0](src/simon/data/LICENSE.md), since some clues are adapted
  from ויקימילון (CC BY-SA). Share-alike applies to adapted word lists too.

Copyright (C) 2026 Tomer Shimshi
