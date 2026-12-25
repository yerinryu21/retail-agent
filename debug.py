import uuid
from getpass import getpass

from core import build_agent

agent = build_agent(getpass("Database password: "), 5)

for question in ["How many days do I have to return an item?",
                 "Can I send my shoes back?"]:
    print("\n=== " + question)
    result = agent.invoke({"messages": [{"role": "user", "content": question}]},
                          {"configurable": {"thread_id": str(uuid.uuid4())}})
    for message in result["messages"][1:]:
        for call in getattr(message, "tool_calls", []):
            print("CALL:", call["name"], call["args"])
        if message.type == "tool":
            print("RESULT:\n" + message.content)
    print("ANSWER:", result["messages"][-1].content)