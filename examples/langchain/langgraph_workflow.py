"""Example: Using agent-memory-system with LangGraph for task routing."""

import os
from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI

from agent_memory import MemorySystem
from agent_memory.langchain_adapter import AgentMemoryRetriever


class TaskState(TypedDict):
    """State for task execution workflow."""
    task_id: str
    task_description: str
    agent_id: str
    confidence: float
    similar_tasks: list
    result: str
    duration_min: int


# Initialize memory system
memory = MemorySystem(openai_api_key=os.getenv("OPENAI_API_KEY"))

# Initialize LLM
llm = ChatOpenAI(model="gpt-4")


def route_task(state: TaskState) -> TaskState:
    """Route task to best agent based on history."""
    agent, confidence, duration = memory.get_best_agent(state["task_description"])
    
    # Find similar tasks
    similar = memory.find_similar(state["task_description"], n_results=3)
    
    state["agent_id"] = agent
    state["confidence"] = confidence
    state["similar_tasks"] = [
        {
            "description": s.description,
            "solution": s.solution_summary,
            "similarity": s.similarity
        }
        for s in similar
    ]
    
    return state


def execute_task(state: TaskState) -> TaskState:
    """Execute task with context from similar tasks."""
    # Build context from similar tasks
    context = "\n".join([
        f"- {t['description']}: {t['solution']} (similarity: {t['similarity']:.1%})"
        for t in state["similar_tasks"]
    ])
    
    prompt = f"""Task: {state['task_description']}

Agent: {state['agent_id']} (confidence: {state['confidence']:.1%})

Similar successful tasks:
{context}

Execute the task and provide solution."""
    
    # Simulate execution (in real system, call actual agent)
    response = llm.invoke(prompt)
    
    state["result"] = response.content
    state["duration_min"] = 10  # Would be actual duration
    
    return state


def store_result(state: TaskState) -> TaskState:
    """Store execution result in memory."""
    memory.store_task(
        task_id=state["task_id"],
        description=state["task_description"],
        agent=state["agent_id"],
        status="success",
        duration_min=state["duration_min"],
        solution=state["result"]
    )
    
    return state


# Build workflow graph
workflow = StateGraph(TaskState)

workflow.add_node("route", route_task)
workflow.add_node("execute", execute_task)
workflow.add_node("store", store_result)

workflow.set_entry_point("route")
workflow.add_edge("route", "execute")
workflow.add_edge("execute", "store")
workflow.add_edge("store", END)

app = workflow.compile()


# Example usage
if __name__ == "__main__":
    result = app.invoke({
        "task_id": "task_langraph_001",
        "task_description": "Add dark mode toggle to settings page"
    })
    
    print(f"Agent: {result['agent_id']}")
    print(f"Confidence: {result['confidence']:.1%}")
    print(f"Result: {result['result'][:100]}...")
    print(f"Duration: {result['duration_min']} min")
    
    memory.close()
