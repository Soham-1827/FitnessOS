from datetime import datetime
from typing import Annotated

from fastapi import Depends, Path
from sqlalchemy.orm import Session

from app.config import AppConfig, get_config
from app.db import get_db
from app.schemas.common import MAX_ID
from app.time import get_now

# "function" scope commits before the response is sent. The default commits after it, so a client
# could be told a write succeeded and then read stale data, or never learn that the commit failed.
Db = Annotated[Session, Depends(get_db, scope="function")]
Now = Annotated[datetime, Depends(get_now)]
Config = Annotated[AppConfig, Depends(get_config)]
PathId = Annotated[int, Path(ge=1, le=MAX_ID)]
