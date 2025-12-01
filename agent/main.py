import os

import uvicorn
from agent import stream_graph
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

app = FastAPI()

app.add_middleware(
  CORSMiddleware,
  allow_origins=["*"],
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)

class Input(BaseModel):
    message: str
    session_id: str
    user_id: str

@app.get("/health")
def health_check():
  return {"status": "healthy"}

@app.post("/events")
def api_stream_graph(input: Input):
  return StreamingResponse(
    stream_graph(
      user_prompt=input.message,
      session_id=input.session_id,
      user_id=input.user_id
    ),
    media_type="text/event-stream",
  )

if __name__ == "__main__":
  uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))