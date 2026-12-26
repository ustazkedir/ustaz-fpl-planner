# Ustaz FPL Planner

Fantasy Premier League points predictions, transfers, captain and chip suggestions for the next 1 to 8 gameweeks.

- **Page:** https://ustazkedir.github.io/ustaz-fpl-planner/
- **Add a team:** put its FPL ID on a new line in `teams.txt`.
- **Sync now:** Actions tab, "Sync data and predictions", Run workflow.

A GitHub Action checks about every 15 minutes (GitHub skips some) and syncs when the data is over 10 hours old, a deadline is within 3 hours, or a deadline has just passed.

- `index.html`, `app.js`: the page
- `planner.js`: transfer plans, worked out in the browser
- `live.js`: live points, league ranks and player impact
- `relay/worker.js`: the Cloudflare Worker that passes public FPL data to the page
- `engine/`: the model
- `data/`: what the page reads (`press.json` holds the press conference notes, written once a day)

Data: [FPL Core Insights](https://github.com/olbauday/FPL-Core-Insights) and the public FPL API.
A personal fan project, not affiliated with the Premier League.
