from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import os
from dotenv import load_dotenv
import vertexai
from vertexai import agent_engines

# Load environment variables
load_dotenv()

# Initialize FastAPI app
app = FastAPI(
    title="Rainflower Ticket Agent API",
    description="API for managing Rainflower Ticket Agent deployments and sessions",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Vertex AI
project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
location = os.getenv("GOOGLE_CLOUD_LOCATION")
bucket = os.getenv("GOOGLE_CLOUD_STAGING_BUCKET")

if not all([project_id, location, bucket]):
    raise ValueError("Missing required environment variables. Please check GOOGLE_CLOUD_PROJECT, GOOGLE_CLOUD_LOCATION, and GOOGLE_CLOUD_STAGING_BUCKET")

vertexai.init(
    project=project_id,
    location=location,
    staging_bucket=bucket,
)

# Pydantic models for request/response validation
class SessionCreateRequest(BaseModel):
    user_id: str = "default_user"

class SessionCreateResponse(BaseModel):
    session_id: str
    user_id: str
    app_name: str
    last_update_time: str

class SessionResponse(BaseModel):
    id: str
    userId: str
    appName: str
    lastUpdateTime: float
    state: dict

class MessageRequest(BaseModel):
    message: str
    user_id: str = "default_user"

class MessageResponse(BaseModel):
    response: str

@app.get("/deployments/", response_model=List[Dict[str, str]])
async def list_deployments():
    """List all deployments."""
    try:
        deployments = agent_engines.list()
        print(deployments)
        return [{"resource_name": d.resource_name} for d in deployments]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/sessions/", response_model=SessionCreateResponse)
async def create_session(request: SessionCreateRequest, resource_id: str):
    """Create a new session for a user."""
    try:
        remote_app = agent_engines.get(resource_id)
        remote_session = remote_app.create_session(user_id=request.user_id)
        return {
            "id": remote_session["id"],
            "userId": remote_session["userId"],
            "appName": remote_session["appName"],
            "lastUpdateTime": remote_session["lastUpdateTime"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/sessions/", response_model=List[SessionResponse])
async def list_sessions(resource_id: str = "1187252655672524800", user_id: str = "test_user"):
    """List all sessions for a user with formatted output."""
    try:
        remote_app = agent_engines.get(resource_id)
        sessions_data = remote_app.list_sessions(user_id=user_id)
        
        formatted_sessions = []
        for session in sessions_data.get("sessions", []):
            formatted_session = {
                "id": session.get("id"),
                "userId": session.get("userId"),
                "appName": session.get("appName"),
                "lastUpdateTime": session.get("lastUpdateTime"),
                "state": session.get("state", {})
            }
            formatted_sessions.append(formatted_session)
        
        return formatted_sessions
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/sessions/{session_id}", response_model=SessionResponse)
async def get_session(resource_id: str, user_id: str, session_id: str):
    """Get details of a specific session."""
    try:
        remote_app = agent_engines.get(resource_id)
        session = remote_app.get_session(user_id=user_id, session_id=session_id)
        return session
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

@app.post("/messages/", response_model=MessageResponse)
async def send_message(message_request: MessageRequest, resource_id: str, session_id: str):
    """Send a message to the agent in a specific session."""
    try:
        remote_app = agent_engines.get(resource_id)
        response_text = ""
        
        for event in remote_app.stream_query(
            user_id=message_request.user_id,
            session_id=session_id,
            message=message_request.message
        ):
            if event.get("content", {}).get("parts", [{}])[0].get("text"):
                response_text += event["content"]["parts"][0]["text"]
        
        return {"response": response_text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
