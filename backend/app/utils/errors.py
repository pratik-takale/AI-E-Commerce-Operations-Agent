from typing import NoReturn

from fastapi import HTTPException


def fail(status_code: int, code: str, message: str, **extra) -> NoReturn:
    """Raise a business error in one shape: {"detail": {"code": ..., "message": ...}}"""
    raise HTTPException(status_code=status_code, detail={"code": code, "message": message, **extra})