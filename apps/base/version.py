from apps.base.templatetags.vite import _get_manifest, vite_settings

# Every `/api/` response names the build in this header, so the SPA notices a deploy on its next API call.
APP_VERSION_HEADER = "X-App-Version"


def get_app_version() -> str:
    """Return the hashed filename of the SPA's entry bundle, which changes whenever a build changes the frontend."""
    if vite_settings.VITE_DEV_MODE is True:
        return "dev"
    try:
        manifest = _get_manifest()
    except (FileNotFoundError, ValueError):
        return "unknown"
    entry = manifest.get("js/app.ts") or {}
    return entry.get("file", "unknown")
