import asyncio
import os
import sys

from dotenv import load_dotenv
load_dotenv()

# Add current directory to path
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from app.agent import markdown_agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

async def test():
    # Print the API key to make sure it is loaded (obscured)
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    print("API Key loaded:", key[:6] + "..." if key else "None")
    
    session_service = InMemorySessionService()
    session_id = "test_session"
    await session_service.create_session(app_name="app", user_id="system", session_id=session_id)
    
    runner = Runner(agent=markdown_agent, app_name="app", session_service=session_service)
    
    try:
        async for event in runner.run_async(
            user_id="system",
            session_id=session_id,
            new_message=types.Content(role="user", parts=[types.Part.from_text(text="Say hello")]),
        ):
            print(f"Event type: {type(event)}, content: {getattr(event, 'content', None)}")
            if hasattr(event, "is_final_response") and event.is_final_response():
                print("Is final response!")
                content = event.content
                print(f"Content type: {type(content)}")
                if content:
                    print(f"Parts: {content.parts}")
    except Exception as e:
        print("Error during runner.run_async:", e)

if __name__ == "__main__":
    asyncio.run(test())
