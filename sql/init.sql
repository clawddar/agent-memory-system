-- Agent Memory System Schema

-- Tasks table
CREATE TABLE tasks (
    id TEXT PRIMARY KEY,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    description TEXT NOT NULL,
    status TEXT NOT NULL, -- 'pending', 'running', 'success', 'failed', 'timeout'
    agent_id TEXT,
    project TEXT,
    task_type TEXT,
    priority INTEGER DEFAULT 0
);

CREATE INDEX idx_tasks_status ON tasks(status);
CREATE INDEX idx_tasks_agent ON tasks(agent_id);
CREATE INDEX idx_tasks_type ON tasks(task_type);
CREATE INDEX idx_tasks_created ON tasks(created_at);

-- Execution history
CREATE TABLE executions (
    id SERIAL PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES tasks(id),
    agent_id TEXT NOT NULL,
    started_at TIMESTAMP NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMP,
    duration_min INTEGER,
    status TEXT NOT NULL, -- 'success', 'failed', 'timeout'
    exit_code INTEGER,
    error_message TEXT,
    solution_summary TEXT,
    reference_task TEXT, -- Link to similar task that helped
    confidence REAL, -- Routing confidence (0-1)
    predicted_duration INTEGER -- What we predicted
);

CREATE INDEX idx_exec_task ON executions(task_id);
CREATE INDEX idx_exec_agent ON executions(agent_id);
CREATE INDEX idx_exec_status ON executions(status);
CREATE INDEX idx_exec_started ON executions(started_at);

-- Techniques used in solutions
CREATE TABLE techniques (
    execution_id INTEGER REFERENCES executions(id),
    technique TEXT NOT NULL,
    PRIMARY KEY (execution_id, technique)
);

-- Agent performance stats (materialized view)
CREATE TABLE agent_stats (
    agent_id TEXT NOT NULL,
    task_type TEXT NOT NULL,
    total_tasks INTEGER DEFAULT 0,
    successes INTEGER DEFAULT 0,
    failures INTEGER DEFAULT 0,
    timeouts INTEGER DEFAULT 0,
    avg_duration REAL,
    success_rate REAL,
    last_updated TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (agent_id, task_type)
);

-- Function to update agent stats
CREATE OR REPLACE FUNCTION update_agent_stats()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO agent_stats (agent_id, task_type, total_tasks, successes, failures, timeouts, avg_duration, success_rate)
    SELECT 
        e.agent_id,
        t.task_type,
        COUNT(*) as total,
        SUM(CASE WHEN e.status = 'success' THEN 1 ELSE 0 END) as successes,
        SUM(CASE WHEN e.status = 'failed' THEN 1 ELSE 0 END) as failures,
        SUM(CASE WHEN e.status = 'timeout' THEN 1 ELSE 0 END) as timeouts,
        AVG(e.duration_min) as avg_duration,
        SUM(CASE WHEN e.status = 'success' THEN 1 ELSE 0 END)::float / COUNT(*) as success_rate
    FROM executions e
    JOIN tasks t ON e.task_id = t.id
    WHERE e.agent_id = NEW.agent_id AND t.task_type = (SELECT task_type FROM tasks WHERE id = NEW.task_id)
    GROUP BY e.agent_id, t.task_type
    ON CONFLICT (agent_id, task_type) 
    DO UPDATE SET
        total_tasks = EXCLUDED.total_tasks,
        successes = EXCLUDED.successes,
        failures = EXCLUDED.failures,
        timeouts = EXCLUDED.timeouts,
        avg_duration = EXCLUDED.avg_duration,
        success_rate = EXCLUDED.success_rate,
        last_updated = NOW();
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger to auto-update stats
CREATE TRIGGER update_stats_trigger
AFTER INSERT OR UPDATE ON executions
FOR EACH ROW
EXECUTE FUNCTION update_agent_stats();
