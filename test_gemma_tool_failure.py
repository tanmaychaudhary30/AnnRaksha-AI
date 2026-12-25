
from ollama import chat

# Simulated case database
def get_case_information(case_id: str):
    cases = {
        "TOMATO-001": {
            "crop": "tomato",
            "symptoms": ["Older leaves turning yellow"]
        }
    }

    return cases.get(case_id)


tools = [
    {
        "type": "function",
        "function": {
            "name": "get_case_information",
            "description": "Retrieve a crop investigation case using its ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "case_id": {"type": "string"}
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
            "Retrieve case TOMATO-999 using the available tool. "
            "If it does not exist, clearly report that it was not found. "
            "Do not invent or substitute another case."
        )
    }
]

print("Sending request to Gemma...")

response = chat(
    model="gemma4:12b",
    messages=messages,
    tools=tools
)

if response.message.tool_calls:

    messages.append(response.message)

    for tool_call in response.message.tool_calls:

        function_name = tool_call.function.name
        arguments = tool_call.function.arguments

        print("\nTOOL CALLED:", function_name)
        print("ARGUMENTS:", arguments)

        if function_name == "get_case_information":
            result = get_case_information(**arguments)
        else:
            result = None

        if result is None:
            tool_result = {
                "status": "error",
                "error": "CASE_NOT_FOUND",
                "message": "No case exists with the supplied case ID."
            }
        else:
            tool_result = {
                "status": "success",
                "data": result
            }

        print("\nTOOL RESULT:")
        print(tool_result)

        messages.append({
            "role": "tool",
            "tool_name": function_name,
            "content": str(tool_result)
        })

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
