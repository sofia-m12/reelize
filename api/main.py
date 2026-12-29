import os
import secrets
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, HttpUrl, ValidationError, field_validator
from pydantic_core import PydanticCustomError

import db

load_dotenv()

SOURCES = {
    "instagram.com": "instagram",
    "tiktok.com": "tiktok",
    "youtube.com": "youtube",
    "youtu.be": "youtube",
    "x.com": "x",
    "twitter.com": "x",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not os.environ.get("SAVE_TOKEN"):
        raise RuntimeError("SAVE_TOKEN is not set; add it to .env")
    db.init()
    yield


app = FastAPI(title="Reelize", lifespan=lifespan)


class SaveRequest(BaseModel):
    url: HttpUrl
    note: str | None = None

    @field_validator("url", mode="wrap")
    @classmethod
    def explain_bad_url(cls, value, handler):
        try:
            return handler(value)
        except ValidationError as exc:
            if isinstance(value, str) and "://" not in value:
                reason = "URL is missing http:// or https:// at the start"
            else:
                reason = exc.errors()[0]["msg"]
            raise PydanticCustomError("url_invalid", "{reason}", {"reason": reason}) from None


def check_token(x_token: str = Header(default="")) -> None:
    if not secrets.compare_digest(x_token.encode(), os.environ["SAVE_TOKEN"].encode()):
        raise HTTPException(status_code=401, detail="Bad or missing X-Token")


def source_of(url: str) -> str:
    host = urlsplit(url).hostname or ""
    for domain, source in SOURCES.items():
        if host == domain or host.endswith("." + domain):
            return source
    return "other"


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/save", dependencies=[Depends(check_token)])
def save(body: SaveRequest) -> dict:
    url = str(body.url)
    note = (body.note or "").strip() or None
    return {"id": db.add_save(url, source_of(url), note), "status": "queued"}
