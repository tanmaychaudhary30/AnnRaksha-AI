
from ollama import chat

# A simple local Python tool
def get_case_information(case_id: str):
    cases = {
        "TOMATO-001": {
            "crop": "tomato",
            "symptoms": [
                "Older leaves turning yellow",
                "Brown and dry leaf margins",
                "Some leaves curling"
            ],
            "fertilizer_applied": True,
            "fertilizer_type": None,
            "fertilizer_quantity": None,
            "soil_test_available": False
        }
    }

    return cases.get(case_id, {"error": "Case not found"})


tools = [
    {
        "type": "function",
        "function": {
            "name": "get_case_information",
            "description": "Retrieve stored crop investigation information using a case ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "case_id": {
                        "type": "string",
                        "description": "The investigation case ID"
                    }
                },
                "required": ["case_id"]
            }
        }
    }
]


messages = [
    {
        "role": "user",
        "content": (
            "Investigate case TOMATO-001. "
            "First retrieve its stored information using the available tool. "
            "Then summarize the symptoms and identify missing information. "
            "Do not invent any information."
        )
    }
]

print("Sending request to Gemma...")

response = chat(
    model="gemma4:12b",
    messages=messages,
    tools=tools
)

# Check whether Gemma requested a tool call
if response.message.tool_calls:

    for tool_call in response.message.tool_calls:

        function_name = tool_call.function.name
        arguments = tool_call.function.arguments

        print("\nTOOL CALLED:", function_name)
        print("ARGUMENTS:", arguments)

        if function_name == "get_case_information":
            result = get_case_information(**arguments)
        else:
            result = {"error": "Unknown tool"}

        print("\nTOOL RESULT:")
        print(result)

        messages.append(response.message)

        messages.append({
            "role": "tool",
            "tool_name": function_name,
            "content": str(result)
        })

    # Let Gemma use the returned tool result
    final_response = chat(
        model="gemma4:12b",
        messages=messages,
        tools=tools
    )

    print("\nFINAL RESPONSE:\n")
    print(final_response.message.content)

else:
    print("\nGemma did not call the tool.")
    print(response.message.content)