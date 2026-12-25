# Ustaz FPL Planner

Fantasy Premier League points predictions, transfers, captain and chip suggestions for the next 1 to 8 gameweeks.

- **Page:** https://ustazkedir.github.io/ustaz-fpl-planner/
- **Add a team:** put its FPL ID on a new line in `teams.txt`.
- **Sync now:** Actions tab, "Sync data and predictions", Run workflow.

A GitHub Action checks every hour and syncs when the data is over 10 hours old or a deadline is within 3 hours.
`planner.js` works out transfers in the browser, `engine/` holds the model, `data/` holds what the page reads.

Data: [FPL Core Insights](https://github.com/olbauday/FPL-Core-Insights) and the public FPL API.
A personal fan project, not affiliated with the Premier League.
