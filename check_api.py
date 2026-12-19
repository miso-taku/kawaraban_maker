from openai import OpenAI

client = OpenAI()

response = client.responses.create(
    model="gpt-4.1-mini",
    input="日本語で簡単な自己紹介をしてください。",
)

print(response.output_text)
