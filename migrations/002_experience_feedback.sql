-- Anonymous, optional experience feedback. Never use self-reported trade outcomes as market ground truth.
CREATE TABLE IF NOT EXISTS global_trade_experience_feedback (
  feedback_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  forecast_date date NOT NULL,
  symbol text NOT NULL REFERENCES global_learning_instruments(symbol),
  usefulness smallint NOT NULL CHECK (usefulness BETWEEN 1 AND 5),
  followed_forecast boolean NOT NULL,
  execution_quality text NOT NULL CHECK (execution_quality IN ('not_applicable','good','acceptable','poor','not_executed')),
  self_reported_result text NOT NULL CHECK (self_reported_result IN ('not_shared','positive','neutral','negative')),
  slippage_band text NOT NULL CHECK (slippage_band IN ('not_shared','none','low','medium','high')),
  consent_version text NOT NULL,
  retention_until timestamptz NOT NULL DEFAULT (now() + interval '180 days')
);
CREATE INDEX IF NOT EXISTS global_experience_retention_idx ON global_trade_experience_feedback(retention_until);
CREATE INDEX IF NOT EXISTS global_experience_symbol_date_idx ON global_trade_experience_feedback(symbol, forecast_date);
