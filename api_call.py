import os

from anthropic import Anthropic
from dotenv import load_dotenv


# 프로젝트 폴더의 .env를 불러옵니다.
load_dotenv()

api_key = os.getenv("ANTHROPIC_API_KEY")
if not api_key:
    raise ValueError(
        "ANTHROPIC_API_KEY를 찾을 수 없습니다. "
        ".env 파일 위치와 변수 이름을 확인하세요."
    )

client = Anthropic(api_key=api_key)

message = client.messages.create(
    model="claude-sonnet-5-5",
    max_tokens=1024,
    messages=[
        {
            "role": "user",
            "content": "안녕! 한 문장으로 자기소개해 줘.",
        }
    ],
)

# 응답에서 텍스트 블록만 출력합니다.
for block in message.content:
    if block.type == "text":
        print(block.text)