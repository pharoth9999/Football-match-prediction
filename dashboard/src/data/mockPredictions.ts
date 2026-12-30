import type { Prediction } from '@/types/prediction'

// Illustrative fixtures and probabilities for the class presentation.
export const mockPredictions: Prediction[] = [
  { fixture_id: 1, match_date: '2027-01-09', home_team: 'Arsenal', away_team: 'Everton', prob_home: 0.60, prob_draw: 0.24, prob_away: 0.16 },
  { fixture_id: 2, match_date: '2027-01-09', home_team: 'Brighton', away_team: 'Liverpool', prob_home: 0.22, prob_draw: 0.26, prob_away: 0.52 },
  { fixture_id: 3, match_date: '2027-01-10', home_team: 'Chelsea', away_team: 'Newcastle', prob_home: 0.45, prob_draw: 0.29, prob_away: 0.26 },
  { fixture_id: 4, match_date: '2027-01-10', home_team: 'Aston Villa', away_team: 'Tottenham', prob_home: 0.41, prob_draw: 0.28, prob_away: 0.31 },
  { fixture_id: 5, match_date: '2027-01-11', home_team: 'Fulham', away_team: 'Manchester City', prob_home: 0.15, prob_draw: 0.20, prob_away: 0.65 },
]
