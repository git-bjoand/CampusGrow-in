from fastapi import FastAPI

app = FastAPI(title="CampusGrow-in API")


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "campusgrow-api"}
