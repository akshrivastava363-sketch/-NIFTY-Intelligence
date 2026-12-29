-- Global learning foundation. Apply only to a dedicated PostgreSQL database.
-- No names, emails, account IDs, raw IP addresses or brokerage credentials are stored.
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE TABLE IF NOT EXISTS global_learning_instruments (
  symbol text PRIMARY KEY,
  name text NOT NULL,
  market text NOT NULL,
  exchange text NOT NULL,
  category text NOT NULL CHECK (category IN ('Stock','Index')),
  currency char(3) NOT NULL,
  active boolean NOT NULL DEFAULT true,
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS global_market_contributions (
  contribution_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  forecast_date date NOT NULL,
  symbol text NOT NULL REFERENCES global_learning_instruments(symbol),
  market text NOT NULL,
  currency char(3) NOT NULL,
  horizon text NOT NULL CHECK (horizon = 'next_session'),
  reference_close double precision NOT NULL CHECK (reference_close > 0 AND reference_close < 'Infinity'::float8),
  predicted_close double precision NOT NULL CHECK (predicted_close > 0 AND predicted_close < 'Infinity'::float8),
  range_low double precision NOT NULL CHECK (range_low > 0 AND range_low < 'Infinity'::float8),
  range_high double precision NOT NULL CHECK (range_high >= range_low AND range_high < 'Infinity'::float8),
  probability_down double precision NOT NULL CHECK (probability_down BETWEEN 0 AND 1),
  probability_flat double precision NOT NULL CHECK (probability_flat BETWEEN 0 AND 1),
  probability_up double precision NOT NULL CHECK (probability_up BETWEEN 0 AND 1),
  consent_version text NOT NULL,
  retention_until timestamptz NOT NULL DEFAULT (now() + interval '365 days'),
  CHECK (predicted_close BETWEEN range_low AND range_high),
  CHECK (abs(probability_down + probability_flat + probability_up - 1.0) <= 0.020001)
);
CREATE INDEX IF NOT EXISTS global_contrib_instrument_date_idx ON global_market_contributions(symbol, forecast_date, created_at);
CREATE INDEX IF NOT EXISTS global_contrib_retention_idx ON global_market_contributions(retention_until);
CREATE TABLE IF NOT EXISTS global_market_contribution_outcomes (
  contribution_id uuid PRIMARY KEY REFERENCES global_market_contributions(contribution_id) ON DELETE CASCADE,
  actual_date date NOT NULL,
  actual_close double precision NOT NULL CHECK (actual_close > 0 AND actual_close < 'Infinity'::float8),
  actual_direction text NOT NULL CHECK (actual_direction IN ('DOWN','FLAT','UP')),
  absolute_error_pct double precision NOT NULL CHECK (absolute_error_pct >= 0),
  range_hit boolean NOT NULL,
  evaluated_at timestamptz NOT NULL DEFAULT now(),
  outcome_source text NOT NULL
);
CREATE TABLE IF NOT EXISTS global_model_registry (
  model_version text PRIMARY KEY,
  scope text NOT NULL CHECK (scope IN ('global','regional','instrument')),
  region text,
  artifact_uri text NOT NULL,
  artifact_sha256 char(64) NOT NULL,
  evaluation jsonb NOT NULL,
  status text NOT NULL CHECK (status IN ('candidate','approved','rejected','active','rolled_back','retired')),
  created_at timestamptz NOT NULL DEFAULT now(),
  promoted_at timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_model_per_scope ON global_model_registry(scope, COALESCE(region,'')) WHERE status='active';
CREATE TABLE IF NOT EXISTS global_learning_audit (
  event_id bigserial PRIMARY KEY,
  event_type text NOT NULL,
  model_version text,
  details jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);
-- Short-lived keyed hashes support abuse throttling without persisting raw IPs.
CREATE TABLE IF NOT EXISTS global_contribution_rate_limits (
  token_hash char(64) PRIMARY KEY,
  window_started_at timestamptz NOT NULL,
  request_count integer NOT NULL CHECK (request_count >= 0),
  expires_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS global_rate_limit_expiry_idx ON global_contribution_rate_limits(expires_at);
