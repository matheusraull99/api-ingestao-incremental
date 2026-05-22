"""API fake para testar ingestão. Roda em http://localhost:8000"""
from datetime import datetime, timedelta
from fastapi import FastAPI, Query
import uvicorn

app = FastAPI()
BASE = datetime(2025, 1, 1)
RECORDS = [
    {"id": i, "name": f"item-{i}", "updated_at": (BASE + timedelta(hours=i)).isoformat()}
    for i in range(1, 501)
]


@app.get("/items")
def list_items(since: str | None = None, page: int = 1, page_size: int = 50):
    data = RECORDS
    if since:
        data = [r for r in data if r["updated_at"] > since]
    start = (page - 1) * page_size
    return {"data": data[start:start + page_size], "total": len(data),
            "next_page": page + 1 if start + page_size < len(data) else None}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
