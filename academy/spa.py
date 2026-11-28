from pathlib import Path

from django.conf import settings
from django.http import FileResponse, HttpResponse


def spa(request):
    root = Path(settings.SPA_DIR).resolve()
    raw = request.path.lstrip("/")
    candidate = (root / raw).resolve() if raw else root
    if raw and root in candidate.parents and candidate.is_file():
        return FileResponse(candidate.open("rb"))
    index = root / "index.html"
    if index.is_file():
        return HttpResponse(index.read_text(encoding="utf-8"), content_type="text/html; charset=utf-8")
    return HttpResponse(
        "Frontend is not built. Run `npm install && npm run build` in `frontend/`.",
        content_type="text/plain; charset=utf-8",
        status=503,
    )
