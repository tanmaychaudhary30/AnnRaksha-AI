
from ollama import chat

image_path = r"C:\Users\chaud\AnnRaksha\tomato.jpg"

prompt = """
Act as a crop-health observation assistant.

1. Describe only symptoms visibly present in the photograph.
2. Identify affected plant parts.
3. Describe the shape, colour and distribution of spots.
4. Separate direct observations from possible interpretations.
5. List up to three possible causes, if supported by observations.
6. Explain what cannot be determined from this image.
7. Do not invent symptoms.
8. Do not make a definitive diagnosis.
9. Do not recommend pesticides.

Return a structured investigation report.
"""

response = chat(
    model="gemma4:12b",
    messages=[
        {
            "role": "user",
            "content": prompt,
            "images": [image_path]
        }
    ]
)

print("\nGEMMA 4 VISION REPORT\n")
print(response.message.content)