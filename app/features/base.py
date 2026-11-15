"""
app/features/base.py

Here i will want to keep some ways of differnet songs model
"""

from typing import Literal


from pydantic import BaseModel, Field

#


class SongProvider(BaseModel):
    name: Literal["suno", "acemusic"] = Field(
        description="I will just keep the name now",
    )


class ParsedSongLink(BaseModel):
    provider: SongProvider
    song_id: str
    url: str
