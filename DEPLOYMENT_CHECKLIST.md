# Deployment checklist

- [ ] Create a private GitHub repository.
- [ ] Upload project contents; keep `.env` and bot tokens out of Git.
- [ ] Add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` as GitHub Actions secrets.
- [ ] Enable Actions and run the monitor once to establish a baseline.
- [ ] Open repository Settings → Pages.
- [ ] Set Pages source to **GitHub Actions**.
- [ ] Upload the updated project files, including `docs/index.html`.
- [ ] Run the workflow and wait for the `deploy-dashboard` job.
- [ ] Open the Pages URL from the deployment job.
- [ ] Confirm status, result counts, missing-results table, and workflow log link.

Privacy: On GitHub Free, Pages generally requires a public repository. If you publish the dashboard, its result metadata becomes public. Do not include student personal data or credentials.
