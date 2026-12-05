# Commands by scenario

What to type for each thing you may want to test, with this fork's Moroccan persona set
([personas.json](../personas.json): 40 personas, 25 Android and 15 iOS, Darija, Arabic, French
and English). Every id below exists in that file and is checked by
[tests/test_matrix.py](../tests/test_matrix.py). The `web` platform ships no persona here, so
every command keeps its default `web_personas=none`.

Needs `gh` (logged in), `python3` and `openssl`.

## Once, on your machine

```bash
./setup.sh                     # key pair, repo secrets and the Claude token (Windows: .\setup.ps1)
gh secret set SOURCE_REPO_TOKEN  # only if your app repo is private (a read-only token)
```

`setup.sh` keeps the private key in `~/.mobile-agent-testers/` and commits `results_public.pem`.
Reports are encrypted with it, because the logs and artifacts of a public repo are public.

## The rhythm of every run

```bash
gh workflow run agent-testers.yml -f ...        # 1. start it
gh run list --workflow agent-testers.yml -L 3   # 2. its id (and whether it is still going)
gh run watch <run id>                           # 3. follow it, optional
bash scripts/collect.sh <run id>                # 4. decrypt into runs/<run id>/ + SUMMARY.md
```

Step 4 is where you read the results: `runs/<run id>/SUMMARY.md`, and one folder per persona with
its numbered screenshots and `report.md`. Artifacts expire after 14 days, so collect before then.

## Your app in every command

```bash
-f source_repo=you/app -f app_id=com.you.app -f app_dir=.
```

`app_dir` is the app folder inside that repo (`.` when it is the repo root), `app_id` the Android
package or iOS bundle id. The framework is detected (`framework=auto`): Flutter, React Native,
Expo, Capacitor, native Kotlin and Swift, Kotlin Multiplatform, NativeScript, .NET MAUI. To stop
repeating them, change the `default:` of those inputs in
[.github/workflows/agent-testers.yml](../.github/workflows/agent-testers.yml).

The commands below show only what each scenario adds; keep the three arguments above on each one.

---

## Pick who tests

| Scenario | Command |
|---|---|
| **First look**, 4 testers, ~20 min | `gh workflow run agent-testers.yml` (defaults: `karim,aicha` + `yasmine,brahim`) |
| **Wide sweep**, 10 testers, every axis once | `-f android_personas=karim,aicha,said,khadija,mehdi,samira,anouar -f ios_personas=brahim,ayoub,rim` |
| **Everyone**, 40 jobs | `-f android_personas=all -f ios_personas=all` |
| **One persona** | `-f android_personas=karim -f ios_personas=none` |
| **Android only** / **iOS only** | `-f ios_personas=none` / `-f android_personas=none` |

The wide sweep covers the four languages, font scale 0.8 to 2.0, API 29 to 36, a tablet, a small
phone, right to left, a color filter, a flaky network, increased contrast, reduced motion and the
two extreme iOS text sizes. `all` is one job per persona and one agent each, so it costs 40 phones
of model usage: start small, widen once the app survives the first four.

## By language

| Scenario | Command |
|---|---|
| **Darija** (the biggest group) | `-f android_personas=karim,fatima,said,youssef,abdellah,bouchra,hassan,naima,jalil,wafaa,anouar -f ios_personas=brahim,malika,mounir` |
| **Arabic, right to left** | `-f android_personas=aicha,zineb,tijani,sanae,driss -f ios_personas=anas,imane,habiba` |
| **French** | `-f android_personas=hamza,salma,rachid,omar,ghita,ilham,samira,sanae -f ios_personas=yasmine,laila,nabil,soukaina,rim` |
| **English** | `-f android_personas=mehdi -f ios_personas=sofia,othmane,ayoub,jawad` |
| **One language, cheapest** | `-f android_personas=karim -f ios_personas=brahim -f model=haiku` |

Darija and Modern Standard Arabic both run as `ar-MA` (there is no locale for Darija): what the
agent plays is in its persona text, and several Darija personas are asked to flag wording that is
not natural Darija.

## By device and setting

| Scenario | Command |
|---|---|
| **Largest text and accessibility sizes** | `-f android_personas=said,naima,tijani,ghita,fatima,wafaa,sanae -f ios_personas=brahim,mounir,rim,habiba,malika` |
| **Smallest text and tap targets** | `-f android_personas=anouar,mehdi -f ios_personas=ayoub,sofia` |
| **Color blindness** (all three filters) | `-f android_personas=abdellah,jalil,samira -f ios_personas=soukaina,jawad` |
| **Tablets** | `-f android_personas=khadija,bouchra,wafaa,driss -f ios_personas=anas,sofia,nabil,habiba,rim` |
| **Small and cheap phones** | `-f android_personas=said,rachid,naima,tijani,anouar -f ios_personas=brahim,ayoub,mounir` |
| **Oldest systems** (Android 10-11, older iPhones) | `-f android_personas=rachid,anouar,wafaa,said,naima,tijani,driss,zineb,bouchra -f ios_personas=malika,ayoub` |
| **Newest Android** (15-16) | `-f android_personas=salma,mehdi,samira,sanae -f ios_personas=none` |
| **Bad network** (slow and flaky) | `-f android_personas=karim,zineb,wafaa,driss -f ios_personas=none` |
| **Foldable** | `-f android_personas=omar -f ios_personas=none` |

The network condition is Android only: the emulator throttles it, the Simulator cannot.

## What the testers do

| Scenario | Command |
|---|---|
| **Explore like new users** (default) | nothing to add, the brief is [AGENT_BRIEF.md](../AGENT_BRIEF.md) |
| **One feature end to end** | write `briefs/my-feature.md`, commit it, then `-f brief=briefs/my-feature.md` |
| **Reproduce a bug from an issue** | `-f bug_report=you/app#123 -f android_personas=all` |
| **Reproduce a bug from steps** | `-f bug_report="Open Settings, tap Language, pick Arabic: the app shows a blank screen"` |
| **Improvement report** | `-f brief=briefs/improve.md` |
| **Map every screen**, no model | `-f map=robot -f android_personas=karim -f ios_personas=none` |
| **Map, then an agent for the forms** | `-f map=robot+agent -f android_personas=karim -f ios_personas=none` |

A `bug_report` switches the brief to [briefs/reproduce.md](../briefs/reproduce.md) on its own: each
persona tries the same steps on its own phone, so you see where it reproduces and where it does
not. Keep a brief in this repo, not in the app repo: the agent reads `AGENT_BRIEF.md` and
`briefs/**` from the checkout here.

## Builds

| Scenario | Command |
|---|---|
| **Your own build command** | `-f android_build="flutter build apk --flavor staging" -f apk_path=build/app/outputs/flutter-apk/app-staging.apk` |
| **A prebuilt app** | `-f android_build="curl -fsSL -o app.apk https://.../app.apk" -f apk_path=app.apk` |
| **iOS the same way** | `-f ios_build="<your command>" -f ios_app_path=build/.../Runner.app` |
| **Point the app at staging** | `-f build_args="--dart-define=API_URL=https://staging.you.app"` |
| **A branch or a commit** | `-f ref=my-branch` |
| **Force a framework** | `-f framework=flutter` |

Run inputs are public on a public repo: put keys in the `BUILD_ARGS` secret instead of
`build_args`, and use a staging or short-lived key, never a long-lived one — the app's own build
code can read that secret too.

## Spend less, or spend elsewhere

| Scenario | Command |
|---|---|
| **Cheapest model** | `-f model=haiku` |
| **Best model** | `-f model=opus` |
| **Another provider** | `-f model=<their model name> -f llm_base_url=https://openrouter.ai/api/v1` (key in the `LLM_API_KEY` secret) |
| **Free, no model at all** | `-f map=robot -f android_personas=karim -f ios_personas=none` |

See [docs/cheaper-models.md](cheaper-models.md). Fewer personas is the other lever: one job per
persona, roughly $0.15 to $0.55 of model usage per phone.

## Extras on any run

| Scenario | Command |
|---|---|
| **Record each screen** | `-f record_video=true` |
| **Block more analytics hosts** | `-f block_hosts="app.posthog.com api.mixpanel.com your.tracker.com"` |
| **Replay each agent's path with no model** | `-f replay_path=true -f android_personas=karim -f ios_personas=none` |

## After the run, on your machine

```bash
bash scripts/collect.sh <run id>                       # decrypt + runs/<run id>/SUMMARY.md
python3 scripts/summarize.py runs/<run id>             # the summary again, e.g. after editing
python3 scripts/draft_issues.py runs/<run id>          # draft GitHub issues, dry run, nothing sent
python3 scripts/draft_issues.py runs/<run id> --create --repo you/app   # asks before each issue
python3 scripts/dashboard.py runs/<run id>             # the map of the screens, 127.0.0.1:8765
python3 scripts/dashboard.py --demo                    # the map with made-up data, to look around
SUMMARY_WEBHOOK_URL=https://hooks.slack.com/... python3 scripts/notify.py runs/<run id>
```

`draft_issues.py` prints the drafts with the persona, its device and the local screenshot paths;
nothing reaches GitHub until `--create`, and it asks for each issue with the target repo shown.
The dashboard listens on `127.0.0.1` only and never serves what the agents typed.

## Compare two versions

```bash
gh workflow run agent-testers.yml -f ref=main        -f brief=briefs/improve.md -f android_personas=karim,aicha -f ios_personas=yasmine,brahim
gh workflow run agent-testers.yml -f ref=my-branch   -f brief=briefs/improve.md -f android_personas=karim,aicha -f ios_personas=yasmine,brahim
bash scripts/collect.sh <run A>
bash scripts/collect.sh <run B>
python3 scripts/compare.py runs/<run A> runs/<run B> main my-branch
```

Same personas on both sides, or the table compares nothing: [docs/compare-versions.md](compare-versions.md).

## Replay kept traces, no model

```bash
gh workflow run agent-testers.yml -f android_personas=mehdi -f ios_personas=none \
  -f replay_traces=traces/demo-app -f replay_times=20
```

The traces live in `traces/<app>/<persona>/*.trace.json`, so the folder name must be a persona id
of [personas.json](../personas.json) — `traces/demo-app/mehdi/` holds two paths on the demo app to
try it for free. Add `-f repair=3` to let the agent propose a new step when a trace no longer
replays: [docs/replay.md](replay.md).

## GitLab CI instead of GitHub

One persona per pipeline, from CI/CD > Pipelines > Run pipeline, with `PERSONA` set to an id of
[personas.json](../personas.json) (`karim` by default) — see
[.gitlab-ci.yml](../.gitlab-ci.yml). Android only.

## Check before you push

```bash
python3 -m unittest discover -s tests                        # the whole suite, offline
python3 -m unittest tests.test_matrix -v                     # personas and the job matrix only
PERSONAS=all PLATFORM=android python3 scripts/matrix.py      # the jobs a run would create
PERSONAS=karim,aicha PLATFORM=android python3 scripts/matrix.py
```

`scripts/matrix.py` is what the workflow runs to plan a run: it prints one row per persona with
the device, locale and settings that job would use, and stops on an unknown id, an id of the other
platform, or an unknown color filter or network value. Adding a persona? `tests.test_matrix` also
checks the set still covers every language, screen size, API level, iOS text size, color filter
and network condition, and that each device name is one the emulator or the Simulator knows.
