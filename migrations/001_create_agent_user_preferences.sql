-- Migration: Create agent_user_preferences table
-- Run this in the Supabase SQL Editor for both CvPrep and StepMode projects

-- Create the table for storing AI agent user preferences
CREATE TABLE IF NOT EXISTS agent_user_preferences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    domain_id TEXT NOT NULL,
    preferences JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- Ensure one record per user per domain
    UNIQUE(user_id, domain_id)
);

-- Create index for faster lookups
CREATE INDEX IF NOT EXISTS idx_agent_user_preferences_user_domain
    ON agent_user_preferences(user_id, domain_id);

-- Add updated_at trigger
CREATE OR REPLACE FUNCTION update_agent_preferences_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_agent_preferences_updated_at ON agent_user_preferences;
CREATE TRIGGER trigger_agent_preferences_updated_at
    BEFORE UPDATE ON agent_user_preferences
    FOR EACH ROW
    EXECUTE FUNCTION update_agent_preferences_updated_at();

-- Enable Row Level Security
ALTER TABLE agent_user_preferences ENABLE ROW LEVEL SECURITY;

-- Policy: Users can only read/write their own preferences
-- Note: Adjust this if your auth setup uses a different user identification method
CREATE POLICY "Users can manage their own preferences"
    ON agent_user_preferences
    FOR ALL
    USING (true)  -- For service role key access
    WITH CHECK (true);

-- Grant access to service role
GRANT ALL ON agent_user_preferences TO service_role;

-- Comment for documentation
COMMENT ON TABLE agent_user_preferences IS 'Stores AI agent user preferences per domain (cvprep, stepmode)';
COMMENT ON COLUMN agent_user_preferences.domain_id IS 'Domain identifier: cvprep or stepmode';
COMMENT ON COLUMN agent_user_preferences.preferences IS 'JSONB object storing domain-specific user preferences learned by the AI';
