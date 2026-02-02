"""Optional LangChain integration for agent memory system.

Install with: pip install -r requirements-langchain.txt
"""

from typing import List, Dict, Any, Optional
from langchain.schema import BaseMemory
from langchain.memory import ConversationBufferMemory
from pydantic import Field

from .memory import MemorySystem


class AgentMemoryRetriever(BaseMemory):
    """LangChain-compatible memory retriever using agent-memory-system."""
    
    memory_system: MemorySystem = Field(exclude=True)
    n_results: int = 5
    similarity_threshold: float = 0.7
    memory_key: str = "history"
    
    def __init__(self, memory_system: MemorySystem, **kwargs):
        """Initialize with existing MemorySystem instance."""
        super().__init__(memory_system=memory_system, **kwargs)
    
    @property
    def memory_variables(self) -> List[str]:
        """Return memory variables."""
        return [self.memory_key]
    
    def load_memory_variables(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Load similar past tasks based on current input."""
        query = inputs.get("input", "")
        
        if not query:
            return {self.memory_key: []}
        
        # Find similar tasks
        similar = self.memory_system.find_similar(
            query=query,
            n_results=self.n_results,
            filters={"success": True}
        )
        
        # Filter by threshold
        similar = [s for s in similar if s.similarity >= self.similarity_threshold]
        
        # Format for LangChain
        memory_content = []
        for task in similar:
            memory_content.append({
                "task": task.description,
                "solution": task.solution_summary,
                "agent": task.agent_id,
                "duration": task.duration_min,
                "similarity": task.similarity
            })
        
        return {self.memory_key: memory_content}
    
    def save_context(self, inputs: Dict[str, Any], outputs: Dict[str, Any]) -> None:
        """Save task execution to memory system."""
        task_id = inputs.get("task_id")
        description = inputs.get("input", "")
        agent = inputs.get("agent_id", "unknown")
        status = outputs.get("status", "success")
        duration = outputs.get("duration_min", 0)
        solution = outputs.get("output", "")
        
        if task_id and description:
            self.memory_system.store_task(
                task_id=task_id,
                description=description,
                agent=agent,
                status=status,
                duration_min=duration,
                solution=solution
            )
    
    def clear(self) -> None:
        """Clear not supported (we keep all history)."""
        pass


class AgentMemoryTool:
    """LangChain tool for querying agent memory."""
    
    def __init__(self, memory_system: MemorySystem):
        self.memory = memory_system
    
    def find_similar_tasks(self, query: str, n: int = 5) -> List[Dict[str, Any]]:
        """Find similar tasks from history."""
        similar = self.memory.find_similar(query, n_results=n)
        
        return [
            {
                "task": s.description,
                "solution": s.solution_summary,
                "agent": s.agent_id,
                "similarity": f"{s.similarity:.1%}"
            }
            for s in similar
        ]
    
    def get_agent_stats(self, agent_id: str) -> Dict[str, Any]:
        """Get performance stats for an agent."""
        stats = self.memory.get_agent_stats(agent_id)
        
        if not stats:
            return {"error": "Agent not found"}
        
        return {
            "agent": stats.agent_id,
            "total_tasks": stats.total_tasks,
            "success_rate": f"{stats.success_rate:.1%}",
            "avg_duration": f"{stats.avg_duration:.1f} min"
        }
    
    def recommend_agent(self, task_description: str) -> Dict[str, Any]:
        """Recommend best agent for a task."""
        agent, confidence, duration = self.memory.get_best_agent(task_description)
        
        if not agent:
            return {"error": "No historical data"}
        
        return {
            "agent": agent,
            "confidence": f"{confidence:.1%}",
            "expected_duration": f"{duration} min"
        }
