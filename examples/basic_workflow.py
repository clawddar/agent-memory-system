"""Basic workflow example showing the memory system in action."""

import os
from agent_memory import MemorySystem

# Initialize (reads from env or uses defaults)
memory = MemorySystem(
    openai_api_key=os.getenv("OPENAI_API_KEY")
)

print("=== Agent Memory System Demo ===\n")

# Store some example tasks
print("Storing example tasks...")

memory.store_task(
    task_id="task_001",
    description="Add dark mode toggle to settings page",
    agent="frontend-developer",
    status="success",
    duration_min=12,
    solution="Used React context API for state management and CSS variables for theme switching",
    techniques=["react-context", "css-variables", "localstorage"],
    task_type="ui-toggle"
)

memory.store_task(
    task_id="task_002",
    description="Implement theme switcher in user preferences",
    agent="frontend-developer",
    status="success",
    duration_min=8,
    solution="Toggle component with localStorage persistence",
    techniques=["react-component", "localstorage"],
    task_type="ui-toggle"
)

memory.store_task(
    task_id="task_003",
    description="Fix React login component null check",
    agent="frontend-developer",
    status="success",
    duration_min=15,
    solution="Added error boundary and validation",
    techniques=["error-handling", "validation"],
    task_type="bug-fix"
)

memory.store_task(
    task_id="task_004",
    description="Settings page UI redesign",
    agent="ui-developer",
    status="failed",
    duration_min=120,
    solution=None,
    techniques=[],
    task_type="ui-redesign"
)

print("✓ Stored 4 example tasks\n")

# Query similar tasks
print("=== Finding Similar Tasks ===")
print("Query: 'Add light/dark mode to dashboard'\n")

similar = memory.find_similar(
    "Add light/dark mode to dashboard",
    n_results=3,
    filters={"success": True}
)

for i, task in enumerate(similar, 1):
    print(f"{i}. [{task.similarity:.1%} similar] {task.description}")
    print(f"   Agent: {task.agent_id} | Duration: {task.duration_min}min | Status: {task.status}")
    print(f"   Techniques: {', '.join(task.techniques)}")
    print(f"   Solution: {task.solution_summary[:60]}...")
    print()

# Get agent stats
print("=== Agent Performance ===")
stats = memory.get_agent_stats("frontend-developer")

if stats:
    print(f"Agent: {stats.agent_id}")
    print(f"Total tasks: {stats.total_tasks}")
    print(f"Success rate: {stats.success_rate:.1%}")
    print(f"Avg duration: {stats.avg_duration:.1f} minutes")
    print()

# Find best agent for new task
print("=== Smart Routing ===")
print("New task: 'Create theme toggle for mobile app'\n")

agent, confidence, duration = memory.get_best_agent(
    "Create theme toggle for mobile app",
    task_type="ui-toggle"
)

print(f"Recommended agent: {agent}")
print(f"Confidence: {confidence:.1%} (based on historical success)")
print(f"Expected duration: {duration} minutes")
print()

print("=== Context Injection Example ===")
print("Agent would receive:")
print(f"""
Task: "Create theme toggle for mobile app"
Agent: {agent} (confidence: {confidence:.1%})
Expected duration: {duration} minutes

Similar successful tasks:
""")

for task in similar[:2]:
    print(f"  • {task.description}")
    print(f"    Solution: {task.solution_summary}")
    print(f"    Techniques: {', '.join(task.techniques)}")
print()

# Close connections
memory.close()
print("Demo complete! 🧠")
