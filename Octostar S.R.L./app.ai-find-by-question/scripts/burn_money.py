from utils.params import OPENAI_MODEL, OPENAI_TOKEN
import backoff
from openai import OpenAI, RateLimitError
from concurrent.futures import ThreadPoolExecutor

client = OpenAI(api_key=OPENAI_TOKEN)

@backoff.on_exception(backoff.expo, RateLimitError)
def burn_money(client, model="gpt-4-turbo"):
    messages = [
        {
            "content": "What is the meaning of life?",
            "role": "user"
        },
        {
            "content": "Answer in a verbose way, be very descriptive.",
            "role": "system"
        }
    ]
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=4096,
        stream=False
    )
    print(response)
    return response.usage.total_tokens

while True:
    with ThreadPoolExecutor(5) as executor:
        executor.submit(burn_money, client=client)