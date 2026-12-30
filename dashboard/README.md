# Premier League match predictions

From this directory, run `npm ci`, then `npm run dev`. Vite prints the local URL.
Use `npm run type-check`, `npm run lint`, and `npm run build` to verify the app.

The five January 2027 fixtures in `src/data/mockPredictions.ts` are illustrative.
All three probabilities are stored as decimals. The highest value is highlighted.
The stadium, pitch mark and team shirt markers are original local artwork.
The three empty sections reserve space for future analysis.

## Club artwork

All ten team markers use the project's original inline SVG shirt drawing and
club colors. The fixed-size markers are decorative; the adjacent team names
identify the clubs. The stadium and pitch mark are also local project artwork.

The Premier League directs badge permission requests to the individual clubs.
No club-issued badge permission was identified for this project, so the
dashboard uses the shirt fallbacks. [Premier League guidance](https://www.premierleague.com/en/about/faq/other)
