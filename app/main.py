from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from app.agent import GreenhouseAgent
from app.errors import AgentError, BotBlockerError
from app.models import ApplyRequest, ApplyResponse

load_dotenv()

app = FastAPI(
    title="Stealth Agent",
    version="1.0.0",
)

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.post("/apply", response_model=ApplyResponse)
async def apply_to_job(request: ApplyRequest):
    agent = GreenhouseAgent()

    try:
        return await agent.run(request)

    except BotBlockerError as error:
        raise HTTPException(
            status_code=400,
            detail={
                "status": "failed",
                "reason": str(error),
            },
        )

    except AgentError as error:
        raise HTTPException(
            status_code=500,
            detail={
                "status": "failed",
                "reason": str(error),
            },
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail={
                "status": "failed",
                "reason": f"Unexpected error: {error}",
            },
        )
    