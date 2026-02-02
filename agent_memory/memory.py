"""Core memory system implementation."""

import os
from typing import List, Optional, Dict, Any
from datetime import datetime

import psycopg2
from psycopg2.extras import RealDictCursor
import chromadb
from chromadb.config import Settings
import openai

from .models import Task, Execution, AgentStats, SimilarTask


class MemorySystem:
    """Hybrid memory system with Postgres + ChromaDB."""
    
    def __init__(
        self,
        postgres_host: str = "localhost",
        postgres_port: int = 5432,
        postgres_db: str = "agent_memory",
        postgres_user: str = "agent",
        postgres_password: str = "agent_password",
        chroma_host: str = "localhost",
        chroma_port: int = 8000,
        openai_api_key: Optional[str] = None
    ):
        """Initialize memory system."""
        # Postgres connection
        self.pg_conn = psycopg2.connect(
            host=postgres_host,
            port=postgres_port,
            database=postgres_db,
            user=postgres_user,
            password=postgres_password
        )
        
        # ChromaDB client
        self.chroma_client = chromadb.HttpClient(
            host=chroma_host,
            port=chroma_port,
            settings=Settings(anonymized_telemetry=False)
        )
        
        # Get or create collection
        self.collection = self.chroma_client.get_or_create_collection(
            name="agent_tasks",
            metadata={"description": "Task embeddings for semantic search"}
        )
        
        # OpenAI for embeddings
        self.openai_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        if self.openai_key:
            openai.api_key = self.openai_key
    
    def _embed(self, text: str) -> List[float]:
        """Generate embedding for text."""
        if not self.openai_key:
            raise ValueError("OpenAI API key required for embeddings")
        
        response = openai.embeddings.create(
            model="text-embedding-3-small",
            input=text
        )
        return response.data[0].embedding
    
    def store_task(
        self,
        task_id: str,
        description: str,
        agent: str,
        status: str,
        duration_min: int,
        solution: Optional[str] = None,
        techniques: Optional[List[str]] = None,
        task_type: Optional[str] = None,
        reference_task: Optional[str] = None,
        confidence: Optional[float] = None,
        predicted_duration: Optional[int] = None
    ) -> None:
        """Store a completed task execution."""
        
        # Store in Postgres
        with self.pg_conn.cursor() as cur:
            # Insert task
            cur.execute("""
                INSERT INTO tasks (id, description, status, agent_id, task_type)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET status = EXCLUDED.status
            """, (task_id, description, status, agent, task_type))
            
            # Insert execution
            cur.execute("""
                INSERT INTO executions (
                    task_id, agent_id, status, duration_min,
                    solution_summary, reference_task, confidence, predicted_duration,
                    completed_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW())
                RETURNING id
            """, (
                task_id, agent, status, duration_min,
                solution, reference_task, confidence, predicted_duration
            ))
            
            execution_id = cur.fetchone()[0]
            
            # Store techniques
            if techniques:
                for tech in techniques:
                    cur.execute("""
                        INSERT INTO techniques (execution_id, technique)
                        VALUES (%s, %s)
                    """, (execution_id, tech))
            
            self.pg_conn.commit()
        
        # Store in ChromaDB
        embedding = self._embed(description)
        
        self.collection.add(
            ids=[task_id],
            embeddings=[embedding],
            documents=[description],
            metadatas=[{
                "agent": agent,
                "status": status,
                "duration": duration_min,
                "task_type": task_type or "general",
                "success": status == "success",
                "techniques": ",".join(techniques) if techniques else ""
            }]
        )
    
    def find_similar(
        self,
        query: str,
        n_results: int = 5,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[SimilarTask]:
        """Find similar tasks via semantic search."""
        
        # Generate query embedding
        query_embedding = self._embed(query)
        
        # Query ChromaDB
        where = {}
        if filters:
            if "success" in filters:
                where["success"] = filters["success"]
            if "task_type" in filters:
                where["task_type"] = filters["task_type"]
        
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=where if where else None
        )
        
        # Get full details from Postgres
        similar_tasks = []
        
        if results['ids'] and results['ids'][0]:
            task_ids = results['ids'][0]
            distances = results['distances'][0] if results['distances'] else [0] * len(task_ids)
            
            with self.pg_conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT 
                        t.id as task_id,
                        t.description,
                        e.agent_id,
                        e.status,
                        e.duration_min,
                        e.solution_summary,
                        ARRAY_AGG(tech.technique) as techniques
                    FROM tasks t
                    JOIN executions e ON t.id = e.task_id
                    LEFT JOIN techniques tech ON e.id = tech.execution_id
                    WHERE t.id = ANY(%s)
                    GROUP BY t.id, t.description, e.agent_id, e.status, e.duration_min, e.solution_summary
                """, (task_ids,))
                
                rows = cur.fetchall()
                
                # Match with distances
                for row in rows:
                    idx = task_ids.index(row['task_id'])
                    similarity = 1 - distances[idx]  # Convert distance to similarity
                    
                    similar_tasks.append(SimilarTask(
                        task_id=row['task_id'],
                        description=row['description'],
                        similarity=similarity,
                        agent_id=row['agent_id'],
                        status=row['status'],
                        duration_min=row['duration_min'],
                        solution_summary=row['solution_summary'],
                        techniques=row['techniques'] if row['techniques'] else []
                    ))
        
        return similar_tasks
    
    def get_agent_stats(
        self,
        agent_id: str,
        task_type: Optional[str] = None
    ) -> Optional[AgentStats]:
        """Get performance stats for an agent."""
        
        with self.pg_conn.cursor(cursor_factory=RealDictCursor) as cur:
            if task_type:
                cur.execute("""
                    SELECT * FROM agent_stats
                    WHERE agent_id = %s AND task_type = %s
                """, (agent_id, task_type))
            else:
                cur.execute("""
                    SELECT 
                        agent_id,
                        'all' as task_type,
                        SUM(total_tasks) as total_tasks,
                        SUM(successes) as successes,
                        SUM(failures) as failures,
                        SUM(timeouts) as timeouts,
                        AVG(avg_duration) as avg_duration,
                        SUM(successes)::float / SUM(total_tasks) as success_rate,
                        MAX(last_updated) as last_updated
                    FROM agent_stats
                    WHERE agent_id = %s
                    GROUP BY agent_id
                """, (agent_id,))
            
            row = cur.fetchone()
            
            if row:
                return AgentStats(**row)
            return None
    
    def get_best_agent(
        self,
        task_description: str,
        task_type: Optional[str] = None
    ) -> tuple[str, float, int]:
        """
        Get best agent for a task based on similar task history.
        
        Returns: (agent_id, confidence, expected_duration)
        """
        # Find similar tasks
        similar = self.find_similar(
            task_description,
            n_results=20,
            filters={"success": True}
        )
        
        if not similar:
            return None, 0.0, 0
        
        # Count agent successes
        agent_scores = {}
        for task in similar:
            if task.agent_id not in agent_scores:
                agent_scores[task.agent_id] = []
            agent_scores[task.agent_id].append({
                'similarity': task.similarity,
                'duration': task.duration_min
            })
        
        # Pick agent with best weighted score
        best_agent = None
        best_score = 0
        avg_duration = 0
        
        for agent, tasks in agent_scores.items():
            # Weight by similarity
            weighted_score = sum(t['similarity'] for t in tasks) / len(tasks)
            
            if weighted_score > best_score:
                best_score = weighted_score
                best_agent = agent
                avg_duration = int(sum(t['duration'] for t in tasks) / len(tasks))
        
        # Get agent stats for confidence
        stats = self.get_agent_stats(best_agent, task_type)
        confidence = stats.success_rate if stats else best_score
        
        return best_agent, confidence, avg_duration
    
    def close(self):
        """Close database connections."""
        self.pg_conn.close()
