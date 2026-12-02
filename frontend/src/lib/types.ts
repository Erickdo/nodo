export type Tier = 1 | 2 | 3;

export interface StorySource {
  name: string;
  domain: string;
  url: string;
}

export interface Entity {
  name: string;
  type: string;
}

export interface Story {
  id: number;
  slug: string;
  title: string;
  original_title: string | null;
  summary: string | null;
  source_excerpt: string | null;
  ai_processed: boolean;
  translated_only?: boolean;
  category: { slug: string; name: string };
  tier: Tier;
  score: number;
  is_breaking: boolean;
  is_trending: boolean;
  image_url: string | null;
  published_at: string;
  updated_at: string;
  source: StorySource | null;
  source_count: number;
  article_count: number;
  entities: Entity[];
  original_language: string | null;
  verification: { status: "unchecked" | "ok" | "review"; note: string | null };
}

export interface ArticleRef {
  id: number;
  publisher: string;
  domain: string;
  url: string;
  original_title: string;
  title_es: string | null;
  original_language: string;
  published_at: string;
  published_at_estimated: boolean;
  collected_at: string;
  signals: Record<string, number | string>;
}

export interface StoryDetail extends Story {
  articles: ArticleRef[];
  score_breakdown: {
    age_hours?: number;
    importance?: number;
    corroboration?: number;
    credibility?: number;
    trend?: number;
    freshness?: number;
    sources?: number;
  };
  collected_at: string | null;
  ai_model: string | null;
  related: Story[];
}

export interface RadarTopic {
  name: string;
  type: string;
  stories_24h: number;
  baseline_daily: number;
  momentum: number;
  coverage_24h: number;
  heat: number;
  intensity: number;
  status: "nuevo" | "en alza" | "estable" | "a la baja";
  hourly: number[];
  story_ids: number[];
}

export interface Radar {
  generated_at: string;
  window_hours?: number;
  topics: RadarTopic[];
  companies?: RadarTopic[];
  technologies?: RadarTopic[];
  people?: RadarTopic[];
  categories_24h?: { slug: string; stories: number }[];
  total_stories_24h: number;
}

export interface PlatformStatus {
  configured: boolean;
  sources_enabled: number;
  sources_healthy: number;
  sources_failing: number;
  stories_total: number;
  stories_24h: number;
  last_update: string | null;
  last_cycle_at: string | null;
  poll_interval_seconds: number;
  ai_enabled: boolean;
  ai_model: string | null;
  ai_mode?: "anthropic" | "libretranslate" | "none";
  update_mode: "periodic";
  version?: string;
}

export interface SourceStatus {
  key: string;
  name: string;
  kind: string;
  homepage: string;
  language: string;
  credibility: number;
  enabled: boolean;
  disabled_reason: string | null;
  is_official: boolean;
  is_aggregator: boolean;
  poll_interval_seconds: number;
  last_fetched_at: string | null;
  last_success_at: string | null;
  last_error: string | null;
  consecutive_failures: number;
  total_items: number;
  health: "ok" | "failing" | "pending" | "disabled";
}

export interface CategoryBlock {
  slug: string;
  name: string;
  description: string;
  stories: Story[];
}

export interface HomeData {
  status: PlatformStatus;
  sources?: SourceStatus[];
  hero?: Story | null;
  breaking?: Story[];
  top10?: Story[];
  latest?: Story[];
  categories?: CategoryBlock[];
  radar?: Radar;
}

export interface SearchResult {
  query: string;
  total: number;
  page: number;
  page_size: number;
  results: Story[];
}
