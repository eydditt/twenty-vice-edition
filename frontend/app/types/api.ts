export type Mode = 'practice' | 'ai'
export type Status = 'playing' | 'won' | 'lost'
export type Action = 'ask' | 'guess' | 'hint'

export interface Player {
  id: string
  email: string
  username: string
}

export interface Line {
  who: 'you' | 'host'
  text: string
}

export interface Game {
  id: string
  category: string
  mode: Mode
  status: Status
  moves_used: number
  max_moves: number
  remaining_moves: number
  hint_used: boolean
  hint_available: boolean
  history: Line[]
  created_at: string
  updated_at: string
  completed_at: string | null
  answer: string | null
  campaign?: { campaign_id: string; district_id: string; level: number }
}

export interface District {
  id: string
  level: number
  name: string
  description: string
}

export interface Campaign {
  id: string
  name: string
  status: 'in_progress' | 'completed'
  revision: number
  current_level: number | null
  current_district: District | null
  total_levels: number
  districts: District[]
  completed_levels: number[]
  unlocked_levels: number[]
  completed_count: number
  active_mission_id: string | null
  active_mission_mode: Mode | null
  completed_at: string | null
  completion_title: string | null
}

export interface CampaignMission {
  game: Game
  resumed: boolean
}

export interface Page<T> {
  items: T[]
  limit: number
  offset: number
  has_more: boolean
}

export interface CompletedStats {
  completed_games: number
  wins: number
  losses: number
  win_rate: number
  average_winning_moves: number | null
  best_win_moves: number | null
}

export interface Stats extends CompletedStats {
  total_games_started: number
  unfinished_games: number
}

export interface Legend extends CompletedStats {
  rank: number
  player_id: string
  username: string
}

export interface Rankings extends Page<Legend> {
  player_rank: number | null
}

export interface Move {
  action: Action
  submission_id: string
  text?: string
}
