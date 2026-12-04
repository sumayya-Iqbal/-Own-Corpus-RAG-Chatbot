
"""Privacy-aware Langfuse tracing for the Production RAG Service."""

import logging
import os
import sys
from contextlib import contextmanager

from app.config.settings import settings

logger = logging.getLogger(__name__)

_client = None
_checked = False


def get_langfuse_client():
    global _client, _checked

    if _checked:
        return _client

    _checked = True

    if not (
        settings.LANGFUSE_PUBLIC_KEY
        and settings.LANGFUSE_SECRET_KEY
    ):
        logger.warning("Langfuse credentials are not configured.")
        return None

    try:
        os.environ.setdefault(
            "LANGFUSE_PUBLIC_KEY",
            settings.LANGFUSE_PUBLIC_KEY,
        )
        os.environ.setdefault(
            "LANGFUSE_SECRET_KEY",
            settings.LANGFUSE_SECRET_KEY,
        )
        os.environ.setdefault(
            "LANGFUSE_BASE_URL",
            settings.LANGFUSE_BASE_URL,
        )
        os.environ.setdefault(
            "LANGFUSE_HOST",
            settings.LANGFUSE_BASE_URL,
        )

        from langfuse import get_client

        _client = get_client()

        if hasattr(_client, "auth_check"):
            logger.info(
                "Langfuse authentication: %s",
                _client.auth_check(),
            )

        return _client

    except Exception:
        logger.exception("Langfuse initialization failed.")
        return None


@contextmanager
def observation(
    name: str,
    *,
    as_type: str = "span",
    input_data=None,
    safe_input_data=None,
    metadata=None,
    model=None,
):
    """
    Create a Langfuse observation.

    input_data:
        Actual content. Recorded only when content capture is enabled.

    safe_input_data:
        Non-sensitive operational information. Always recorded.
    """

    client = get_langfuse_client()

    if client is None or not hasattr(
        client, "start_as_current_observation"
    ):
        yield None
        return

    kwargs = {
        "as_type": as_type,
        "name": name,
    }

    if model:
        kwargs["model"] = model

    if settings.LANGFUSE_CAPTURE_CONTENT:
        if input_data is not None:
            kwargs["input"] = input_data

    elif safe_input_data is not None:
        kwargs["input"] = safe_input_data

    if metadata:
        kwargs["metadata"] = metadata

    try:
        manager = client.start_as_current_observation(**kwargs)
        span = manager.__enter__()

    except Exception:
        logger.exception(
            "Unable to start Langfuse observation: %s",
            name,
        )
        yield None
        return

    body_error = (None, None, None)

    try:
        yield span

    except BaseException:
        body_error = sys.exc_info()
        raise

    finally:
        try:
            manager.__exit__(*body_error)
        except Exception:
            logger.exception(
                "Unable to close Langfuse observation: %s",
                name,
            )


def update_observation(
    span,
    *,
    output=None,
    safe_output_data=None,
    metadata=None,
    usage_details=None,
):
    """
    Update an observation.

    output:
        Actual content. Recorded only when content capture is enabled.

    safe_output_data:
        Non-sensitive operational results. Always recorded.
    """

    if span is None:
        return

    kwargs = {}

    if settings.LANGFUSE_CAPTURE_CONTENT:
        if output is not None:
            kwargs["output"] = output

    elif safe_output_data is not None:
        kwargs["output"] = safe_output_data

    if metadata:
        kwargs["metadata"] = metadata

    if usage_details is not None:
     kwargs["usage_details"] = usage_details

    if not kwargs:
        return

    try:
        span.update(**kwargs)

    except Exception:
        logger.exception("Unable to update Langfuse observation.")
