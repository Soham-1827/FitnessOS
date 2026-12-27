from datetime import datetime
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.config import AppConfig, get_config
from app.db import get_db
from app.time import get_now

Db = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]
Config = Annotated[AppConfig, Depends(get_config)]
