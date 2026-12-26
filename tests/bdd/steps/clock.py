"""Steps for sdk/core/clock.feature."""

from __future__ import annotations

import os
import time
from datetime import datetime

from pytest_bdd import given, parsers, then, when

from porto_sdk.catalog_time import Period, contains, pick, provider_date


@when(parsers.parse('the provider date of "{instant}" in "{zone}" is read'))
def read_provider_date(instant: str, zone: str, context):
    context["provider_date"] = provider_date(
        datetime.fromisoformat(instant.replace("Z", "+00:00")), zone
    )


@then(parsers.parse('the provider date is "{expected}"'))
def provider_date_is(expected: str, context):
    assert context["provider_date"].isoformat() == expected


@given(parsers.parse('the reference instant is "{instant}"'))
def reference_instant(instant: str, context):
    context["as_of"] = datetime.fromisoformat(instant.replace("Z", "+00:00"))


@given(parsers.parse('the system timezone is "{timezone}"'))
def system_timezone(timezone: str, context):
    os.environ["TZ"] = timezone
    if hasattr(time, "tzset"):
        time.tzset()
    context["system_timezone"] = timezone


@then(parsers.parse("the resolved amount is {amount:d}"))
def resolved_amount_is(amount: int, context):
    assert context["resolved"].amount == amount


@then("the resolution is rejected")
def resolution_rejected(context):
    assert context["resolution_error"] is not None


@given(parsers.parse('a service is open from "{start}"'))
@given(parsers.parse('a service is available from "{start}" until "{end}"'))
def service_life(start: str, context, end: str | None = None):
    context["service_from"] = start
    context["service_to"] = end
    context["service_prices"] = []


@given(parsers.parse('a service price of {amount:d} runs from "{start}" until "{end}"'))
@given(parsers.parse('a service price of {amount:d} runs from "{start}"'))
def service_price(amount: int, start: str, context, end: str | None = None):
    context.setdefault("service_prices", []).append(Period(amount, start, end))


@when(parsers.parse('the service is read on "{day}"'))
def read_service(day: str, context):
    on = datetime.fromisoformat(day).date()
    context["service_open"] = contains(on, context["service_from"], context.get("service_to"))
    chosen = pick(context["service_prices"], on)
    context["service_amount"] = chosen.amount if chosen else None


@then("the service is available")
def service_available(context):
    assert context["service_open"] is True


@then("the service is not available")
def service_unavailable(context):
    assert context["service_open"] is False


@then(parsers.parse("the service amount is {amount:d}"))
def service_amount_is(amount: int, context):
    assert context["service_amount"] == amount
