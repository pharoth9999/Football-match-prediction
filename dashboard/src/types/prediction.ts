export interface Prediction {
  fixture_id: number
  match_date: string
  home_team: string
  away_team: string
  prob_home: number
  prob_draw: number
  prob_away: number
}
