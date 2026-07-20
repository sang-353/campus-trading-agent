import asyncio
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.memory import MemorySaver

from src.graph.state import AgentState
from langchain_core.messages import HumanMessage


# 子图：包含一个 interrupt 节点
child = StateGraph(AgentState)
child.add_node("child_step", lambda s: {"final_response": "child done"})
child.add_node("child_confirm", lambda s: {"publish_confirmed": interrupt({"type": "test_interrupt", "draft": {"name": "test"}})})
child.add_edge(START, "child_step")
child.add_edge("child_step", "child_confirm")
child.add_edge("child_confirm", END)
compiled_child = child.compile()

# 父图：将子图作为一个节点
parent = StateGraph(AgentState)
parent.add_node("child_workflow", compiled_child)
parent.add_edge(START, "child_workflow")
parent.add_edge("child_workflow", END)
compiled_parent = parent.compile(checkpointer=MemorySaver())


async def main():
    config = {"configurable": {"thread_id": "test_subgraph"}}

    # 第一次 ainvoke：应被 interrupt
    async for event in compiled_parent.astream(
        {"messages": [HumanMessage(content="test")], "user_id": "u1", "session_id": "s1", "final_response": ""},
        config=config,
        stream_mode="updates",
    ):
        pass

    state = compiled_parent.get_state(config)
    print(f"interrupts found: {len(state.interrupts) if state.interrupts else 0}")
    if state.interrupts:
        print(f"interrupt value: {state.interrupts[0].value}")

    # 第二次：用 Command(resume=...) 恢复
    async for event in compiled_parent.astream(
        Command(resume={"confirmed": True}),
        config=config,
        stream_mode="updates",
    ):
        print(f"resume event: {event}")


asyncio.run(main())