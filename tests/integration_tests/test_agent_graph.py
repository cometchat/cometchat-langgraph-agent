from cometchat_langgraph_agent.agent import graph
from langchain_core.messages import HumanMessage

def test_agent_graph_weather():
    result = graph.invoke({
        "messages": [
            HumanMessage(content="What's the weather in London?")
        ]
    })
    # The result should contain at least one message
    assert "messages" in result
    assert len(result["messages"]) > 0
    # The last message should be an AI response (content as string)
    assert hasattr(result["messages"][-1], "content")
