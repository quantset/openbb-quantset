"""Builds a fetcher from its parts, so every model is declared the same way."""

from __future__ import annotations

import types
from typing import Any, Awaitable, Callable

from openbb_core.provider.abstract.fetcher import Fetcher

PERCENT = {"x-unit_measurement": "percent", "x-frontend_multiply": 100}
MULTI = {"symbol": {"multiple_items_allowed": True}}


def make_fetcher(
    name: str,
    query_type: type,
    model: type,
    extract: Callable[[Any, dict[str, str] | None], Awaitable[list[dict]]],
    shape: Callable[[Any, list[dict]], list[dict]] | None = None,
    *,
    doc: str = "",
    single: bool = False,
) -> type[Fetcher]:
    """A Fetcher class named `name` that reads rows with `extract`, reshapes them with `shape` and
    validates them as `model`. With single=True the model holds one object, not a list of rows."""

    def transform_query(params: dict[str, Any]):
        return query_type(**params)

    # OpenBB calls these by keyword, so the argument names are part of the interface.
    async def aextract_data(query, credentials: dict[str, str] | None, **kwargs: Any):  # noqa: ARG001
        return await extract(query, credentials)

    keep = set(model.model_fields) | set(getattr(model, "__alias_dict__", {}).values())
    keep |= {field.alias for field in model.model_fields.values() if field.alias}

    def transform_data(query, data, **kwargs: Any):  # noqa: ARG001
        rows = shape(query, data) if shape else data
        if single:
            return model.model_validate(rows)
        # Only documented fields are returned, so a response never carries a column the reference does not explain.
        return [model.model_validate({key: value for key, value in row.items() if key in keep}) for row in rows]

    body = {
        "__doc__": doc or (model.__doc__ or ""),
        "__module__": model.__module__,
        "require_credentials": False,
        "transform_query": staticmethod(transform_query),
        "aextract_data": staticmethod(aextract_data),
        "transform_data": staticmethod(transform_data),
    }
    result = model if single else list[model]
    return types.new_class(name, (Fetcher[query_type, result],), {}, lambda namespace: namespace.update(body))
