# Deployment checklist

- [ ] Create a private GitHub repository.
- [ ] Upload project contents; keep `.env` and bot tokens out of Git.
- [ ] Create Telegram bot with @BotFather.
- [ ] Send `/start` to the bot.
- [ ] Add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` as GitHub Actions secrets.
- [ ] Enable Actions.
- [ ] Manually run workflow once and confirm the baseline is saved.
- [ ] Check the next scheduled run in Actions.
- [ ] Confirm `data/state.json` is committed by `github-actions[bot]`.

Do not include your existing project's `.env` file in this repository. If its credentials were exposed in a shared archive or repository, rotate them.
