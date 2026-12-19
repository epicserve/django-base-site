from apps.base.version import APP_VERSION_HEADER, get_app_version


class AppVersionHeaderMiddleware:
    """Name the frontend build on every `/api/` response, errors included (see `frontend/js/utils/api.ts`)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith("/api/"):
            response[APP_VERSION_HEADER] = get_app_version()
        return response
