import os
import re
import stat
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated, BinaryIO

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.api.dependencies import CurrentUser, Database
from app.models import Document
from app.security.authorization import visible_documents

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])
FILENAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,254}")


def not_found() -> HTTPException:
    return HTTPException(404, "Document not found")


def open_regular(path: str, flags: int) -> int:
    # Do not follow a replacement symlink or block on a named pipe.
    return os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK)


def open_document(
    request: Request, file: str, user: CurrentUser, db: Database
) -> Iterator[BinaryIO]:
    if not FILENAME.fullmatch(file):
        raise not_found()

    query = visible_documents(user).where(Document.filename == file).limit(2)
    matches = db.scalars(query).all()
    # A logical name must refer to exactly one authorized record.
    if len(matches) != 1 or not FILENAME.fullmatch(matches[0].storage_path):
        raise not_found()

    try:
        root = Path(request.app.state.documents_dir).resolve(strict=True)
        path = root / matches[0].storage_path
        if not path.resolve(strict=True).is_relative_to(root):
            raise not_found()
    except (OSError, RuntimeError):
        raise not_found() from None

    try:
        with open(path, "rb", opener=open_regular) as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise not_found()
            yield stream
    except OSError:
        raise not_found() from None


@router.get(
    "/download",
    response_class=StreamingResponse,
    responses={
        200: {
            "content": {
                "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
            }
        },
        401: {"description": "Authentication required"},
        404: {"description": "Document not found"},
    },
)
def download_document(
    file: str, stream: Annotated[BinaryIO, Depends(open_document)]
) -> StreamingResponse:
    return StreamingResponse(
        iter(lambda: stream.read(64 * 1024), b""),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{file}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
