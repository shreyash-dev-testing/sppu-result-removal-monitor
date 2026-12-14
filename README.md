# SPPU Result Removal Monitor

A small scheduled monitor for the official SPPU Online Result Dashboard. It records all result rows visible in the dashboard, then alerts a Telegram chat when a previously recorded row disappears from a later successful dashboard fetch.

Official dashboard:
https://onlineresults.unipune.ac.in/result/dashboard/default

## What it does

- Reads all dashboard result rows; it does not restrict monitoring to engineering courses.
- Saves a baseline on its first successful run. It does not send deletion alerts during baseline creation.
- Checks every five minutes through GitHub Actions (subject to GitHub scheduling delays).
- Sends a Telegram alert when a previously seen row is missing.
- Keeps missing rows in history to avoid forgetting them.
- Avoids treating network errors, HTTP errors, empty parses, or obvious block pages as deletions.
- Uses only `requests` and `beautifulsoup4`; no OCR, browser automation, database server, or always-on web process.

## Important limitations

- "Immediate" means the next successful scheduled check, not real-time push from SPPU. GitHub may delay scheduled jobs.
- The monitor detects dashboard-row disappearance. It cannot prove why SPPU removed it; the entry may have been withdrawn, moved, renamed, or temporarily omitted.
- A portal HTML change can stop parsing. On a parse failure, the run exits without updating state or issuing mass-removal alerts.
- GitHub Actions is a free scheduled runner subject to GitHub's current plan quotas and service policies. It is not a guaranteed 24/7 server.
- The first run establishes a baseline. To start with an already-saved history, seed `data/state.json` from a previous snapshot before enabling the schedule.

## Deploy free with GitHub Actions

### 1. Create a Telegram bot

1. Open Telegram and message `@BotFather`.
2. Send `/newbot` and follow the prompts.
3. Copy the bot token. Keep it private.
4. Open your new bot and send `/start`.
5. Obtain your chat ID using `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` after sending `/start`. Find `message.chat.id` in the response.

Do not share the token publicly or commit it to the repository.

### 2. Create a private GitHub repository

1. Create a new **private** repository on GitHub.
2. Upload all files and folders from this project.
3. Ensure the default branch is named `main`.
4. In repository **Settings → Secrets and variables → Actions**, create:
   - `TELEGRAM_BOT_TOKEN` = token from BotFather
   - `TELEGRAM_CHAT_ID` = your Telegram chat ID

### 3. Enable scheduled monitoring

1. Open the repository's **Actions** tab.
2. Enable workflows if GitHub asks.
3. Select **SPPU Result Removal Monitor**.
4. Click **Run workflow** once to create the first baseline.
5. Check the run log. It should say `Initial baseline saved`.
6. Future runs are scheduled every five minutes.

### 4. Verify notifications

Send `/start` to your Telegram bot before running the workflow. You can also run the workflow manually to confirm it can fetch the dashboard and access the Telegram secrets.

## State and privacy

`data/state.json` stores result titles, dates, portal row identifiers, and monitoring status. It does not store student marks, seat numbers, or personal student data. Keep the repository private if you prefer not to publish the monitoring history.

## Local test

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
```

To run once locally, set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` only after the baseline exists. The first run needs no Telegram credentials.


## Dashboard

A static dashboard is included in `docs/index.html`. It displays the latest monitor status, last successful check, tracked/current/missing result counts, missing result rows, and the current result snapshot. It auto-refreshes every 30 seconds.

### Enable GitHub Pages

1. Open repository **Settings → Pages**.
2. Under **Build and deployment → Source**, select **GitHub Actions**.
3. Save.
4. Push the updated project files to `main` and run the `SPPU Result Removal Monitor` workflow.
5. After the `deploy-dashboard` job succeeds, open the Pages URL shown in the job summary. It will usually be `https://<owner>.github.io/<repository>/`.

The dashboard has a manual control that opens the GitHub Actions workflow page. Use **Run workflow** there to start a manual check. A static page intentionally does not contain a GitHub token, so it cannot trigger privileged workflow runs directly.

**Privacy note:** GitHub Pages on a free plan generally requires a public repository. If you enable public Pages, the dashboard and its published result titles/dates are publicly readable. Do not publish private credentials, student marks, seat numbers, or personal data. The state file in this project is intended to contain result listing metadata only.


## Telegram bot commands

The GitHub Actions workflow polls Telegram for commands during each monitor run.
Send `/start` to your bot, then use:

- `/status` — monitoring health and last successful check
- `/check` — request an immediate SPPU check (processed when the next GitHub Actions run starts)
- `/history` — list recently detected missing results
- `/results` — current and tracked result counts
- `/last` — details of the last successful check
- `/help` — command list

**Timing note:** GitHub Actions runs on the configured five-minute schedule, so commands are
not instant. `/check` is handled when the next workflow run polls Telegram. It does not create
a separate always-on bot server. The bot only responds to the Telegram chat matching
`TELEGRAM_CHAT_ID`; keep both GitHub secrets private. Register the same commands with
`@BotFather` using `/setcommands` so they appear in Telegram's menu.
