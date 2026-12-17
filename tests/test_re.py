import json
import unittest

import httpx

from kaa_rest_client.client import KaaClient
from kaa_rest_client.exceptions import KaaApiError, KaaNotFoundError
from kaa_rest_client.re import ReClient
from kaa_rest_client.re_models import (
    ActionType,
    ReResponse,
    Secret,
    SecretList,
    SecretUpsertRequest,
    TriggerType,
)


SECRET_PAYLOAD = {
    "key": "MY_SECRET",
    "value": "fxMukYtUvH2MP27WoShdQv9PxlaMIFZd",
    "createdAt": "2023-06-30T12:30:54.540Z",
    "updatedAt": "2023-06-30T12:30:54.541Z",
}


class ReSecretRouteTests(unittest.IsolatedAsyncioTestCase):
    async def test_secret_dtos_are_exported_from_package_root(self):
        from kaa_rest_client import (
            ReResponse as ExportedReResponse,
            Secret as ExportedSecret,
            SecretList as ExportedSecretList,
            SecretUpsertRequest as ExportedSecretUpsertRequest,
        )

        self.assertIs(ExportedReResponse, ReResponse)
        self.assertIs(ExportedSecret, Secret)
        self.assertIs(ExportedSecretList, SecretList)
        self.assertIs(ExportedSecretUpsertRequest, SecretUpsertRequest)

    async def test_create_secret_sends_dto_and_preserves_location(self):
        seen = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return httpx.Response(
                201,
                headers={"Location": "/re/api/v1/secrets/secret-1"},
                request=request,
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            re = ReClient(KaaClient(base_url="https://example.test", client=http))
            result = await re.create_secret(
                SecretUpsertRequest(key="MY_SECRET", value="secret-value"),
            )

        self.assertEqual(seen[0].method, "POST")
        self.assertEqual(seen[0].url.path, "/re/api/v1/secrets")
        self.assertEqual(json.loads(seen[0].content), {
            "key": "MY_SECRET",
            "value": "secret-value",
        })
        self.assertIsInstance(result, ReResponse)
        self.assertIsNone(result.data)
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.location, "/re/api/v1/secrets/secret-1")

    async def test_list_secrets_parses_dto_and_uses_optional_key_filter(self):
        seen = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return httpx.Response(
                200,
                json={"content": [SECRET_PAYLOAD], "totalElements": 1},
                request=request,
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            re = ReClient(KaaClient(base_url="https://example.test", client=http))

            unfiltered = await re.list_secrets()
            filtered = await re.list_secrets(key="MY_SECRET")

        self.assertEqual(seen[0].method, "GET")
        self.assertEqual(seen[0].url.path, "/re/api/v1/secrets")
        self.assertEqual(dict(seen[0].url.params), {})
        self.assertEqual(dict(seen[1].url.params), {"key": "MY_SECRET"})
        self.assertIsInstance(unfiltered.data, SecretList)
        self.assertIsInstance(unfiltered.data.content[0], Secret)
        self.assertEqual(filtered.data.total_elements, 1)

    async def test_get_update_and_delete_secret_use_item_route(self):
        seen = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            if request.method == "GET":
                return httpx.Response(200, json=SECRET_PAYLOAD, request=request)
            return httpx.Response(204, request=request)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            re = ReClient(KaaClient(base_url="https://example.test", client=http))

            fetched = await re.get_secret("secret-1")
            updated = await re.update_secret(
                "secret-1",
                SecretUpsertRequest(key="MY_SECRET", value="new-value"),
            )
            deleted = await re.delete_secret("secret-1")

        self.assertEqual(
            [(request.method, request.url.path) for request in seen],
            [
                ("GET", "/re/api/v1/secrets/secret-1"),
                ("PUT", "/re/api/v1/secrets/secret-1"),
                ("DELETE", "/re/api/v1/secrets/secret-1"),
            ],
        )
        self.assertEqual(json.loads(seen[1].content), {
            "key": "MY_SECRET",
            "value": "new-value",
        })
        self.assertIsInstance(fetched.data, Secret)
        self.assertEqual(fetched.data.key, "MY_SECRET")
        self.assertEqual(updated.status_code, 204)
        self.assertIsNone(updated.data)
        self.assertEqual(deleted.status_code, 204)
        self.assertIsNone(deleted.data)


class ReTraceTests(unittest.IsolatedAsyncioTestCase):
    async def test_list_traces_only_requests_metadata_when_specified(self):
        seen = []
        page = {"totalElements": 1, "content": [{"traceId": "trace-1"}]}

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return httpx.Response(200, json=page)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            re = ReClient(KaaClient(base_url="https://example.test", client=http))
            await re.list_traces(trace_id="trace-1")
            result = await re.list_traces(
                entity_type="RULE",
                entity_id="12",
                include="RELATED",
                include_metadata="expression,consoleLog,HTTPREQUEST",
            )

        self.assertEqual(dict(seen[0].url.params), {"traceId": "trace-1"})
        self.assertEqual(seen[1].method, "GET")
        self.assertEqual(seen[1].url.path, "/re/api/v1/traces")
        self.assertEqual(dict(seen[1].url.params), {
            "entityType": "RULE",
            "entityId": "12",
            "include": "RELATED",
            "includeMetadata": "expression,consoleLog,HTTPREQUEST",
        })
        self.assertEqual(result, page)

    async def test_get_trace_preserves_order_and_full_metadata(self):
        records = [
            {
                "traceId": "trace-1",
                "entityType": "RULE",
                "metadata": {
                    "expression": "return true;",
                    "console.log_0": "checked",
                    "httpRequest_0": "GET example.test/items?q=a%20b -> 200 (153 ms)",
                },
            },
            {
                "traceId": "trace-1",
                "entityType": "SEND_EMAIL_ACTION",
                "metadata": {"subjectExpression": "return 'Alert';"},
            },
        ]

        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.url.raw_path, b"/re/api/v1/traces/trace-1")
            return httpx.Response(200, json=records)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            re = ReClient(KaaClient(base_url="https://example.test", client=http))
            self.assertEqual(await re.get_trace("trace-1"), records)

    async def test_get_trace_keeps_id_in_one_path_segment(self):
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.raw_path, b"/re/api/v1/traces/a%2Fb%3Fc%23d")
            return httpx.Response(200, json=[])

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            re = ReClient(KaaClient(base_url="https://example.test", client=http))
            await re.get_trace("a/b?c#d")
            for invalid_id in ("", " ", ".", ".."):
                with self.assertRaises(ValueError):
                    await re.get_trace(invalid_id)

    async def test_trace_errors_use_standard_client_exceptions(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.params.get("includeMetadata") == "returnedValue":
                return httpx.Response(400, text="Unknown metadata category")
            return httpx.Response(404, text="Trace with ID unknown not found")

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            re = ReClient(KaaClient(base_url="https://example.test", client=http))
            with self.assertRaisesRegex(KaaApiError, "HTTP 400"):
                await re.list_traces(include_metadata="returnedValue")
            with self.assertRaises(KaaNotFoundError):
                await re.get_trace("unknown")


class ReActionAndTriggerTypeTests(unittest.IsolatedAsyncioTestCase):
    async def test_action_methods_accept_enums_and_valid_legacy_strings(self):
        seen = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return httpx.Response(204, request=request)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            re = ReClient(KaaClient(base_url="https://example.test", client=http))
            await re.update_rule_actions("rule-1", ActionType.WEBHOOK, {})
            await re.create_action(ActionType.WEBHOOK, {})
            await re.list_actions("webhook")
            await re.get_action(ActionType.WEBHOOK, "action-1")
            await re.update_action("webhook", "action-1", {})
            await re.delete_action(ActionType.WEBHOOK, "action-1")

        self.assertEqual(
            [request.url.path for request in seen],
            [
                "/re/api/v1/rules/rule-1/action-types/webhook/actions",
                "/re/api/v1/action-types/webhook/actions",
                "/re/api/v1/action-types/webhook/actions",
                "/re/api/v1/action-types/webhook/actions/action-1",
                "/re/api/v1/action-types/webhook/actions/action-1",
                "/re/api/v1/action-types/webhook/actions/action-1",
            ],
        )

    async def test_trigger_methods_accept_enums_and_valid_legacy_strings(self):
        seen = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return httpx.Response(204, request=request)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            re = ReClient(KaaClient(base_url="https://example.test", client=http))
            await re.update_rule_triggers("rule-1", TriggerType.CRON, {})
            await re.create_trigger(TriggerType.CRON, {})
            await re.list_triggers("cron")
            await re.get_trigger(TriggerType.CRON, "trigger-1")
            await re.update_trigger("cron", "trigger-1", {})
            await re.delete_trigger(TriggerType.CRON, "trigger-1")

        self.assertEqual(
            [request.url.path for request in seen],
            [
                "/re/api/v1/rules/rule-1/trigger-types/cron/triggers",
                "/re/api/v1/trigger-types/cron/triggers",
                "/re/api/v1/trigger-types/cron/triggers",
                "/re/api/v1/trigger-types/cron/triggers/trigger-1",
                "/re/api/v1/trigger-types/cron/triggers/trigger-1",
                "/re/api/v1/trigger-types/cron/triggers/trigger-1",
            ],
        )

    async def test_all_action_methods_reject_unknown_types_before_request(self):
        seen = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return httpx.Response(204, request=request)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            re = ReClient(KaaClient(base_url="https://example.test", client=http))
            calls = [
                lambda: re.update_rule_actions("rule-1", "unknown", {}),
                lambda: re.create_action("unknown", {}),
                lambda: re.list_actions("unknown"),
                lambda: re.get_action("unknown", "action-1"),
                lambda: re.update_action("unknown", "action-1", {}),
                lambda: re.delete_action("unknown", "action-1"),
            ]
            for call in calls:
                with self.assertRaisesRegex(ValueError, "Unknown action type"):
                    await call()

        self.assertEqual(seen, [])

    async def test_all_trigger_methods_reject_unknown_types_before_request(self):
        seen = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return httpx.Response(204, request=request)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            re = ReClient(KaaClient(base_url="https://example.test", client=http))
            calls = [
                lambda: re.update_rule_triggers("rule-1", "unknown", {}),
                lambda: re.create_trigger("unknown", {}),
                lambda: re.list_triggers("unknown"),
                lambda: re.get_trigger("unknown", "trigger-1"),
                lambda: re.update_trigger("unknown", "trigger-1", {}),
                lambda: re.delete_trigger("unknown", "trigger-1"),
            ]
            for call in calls:
                with self.assertRaisesRegex(ValueError, "Unknown trigger type"):
                    await call()

        self.assertEqual(seen, [])

    async def test_rule_attachment_accepts_every_supported_type(self):
        seen = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return httpx.Response(204, request=request)

        allowed_actions = list(ActionType)
        allowed_triggers = list(TriggerType)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            re = ReClient(KaaClient(base_url="https://example.test", client=http))
            for action_type in allowed_actions:
                await re.update_rule_actions("rule-1", action_type, {})
            for trigger_type in allowed_triggers:
                await re.update_rule_triggers("rule-1", trigger_type, {})

        self.assertEqual(
            [request.url.path for request in seen],
            [
                f"/re/api/v1/rules/rule-1/action-types/{member.value}/actions"
                for member in allowed_actions
            ] + [
                f"/re/api/v1/rules/rule-1/trigger-types/{member.value}/triggers"
                for member in allowed_triggers
            ],
        )

    async def test_rule_action_attachment_accepts_send_email(self):
        seen = []
        body = {"positiveActions": ["email-1"], "negativeActions": ["email-2"]}

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return httpx.Response(204, request=request)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            re = ReClient(KaaClient(base_url="https://example.test", client=http))

            await re.update_rule_actions("rule-1", "send-email", body)

        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].method, "PUT")
        self.assertEqual(
            seen[0].url.path,
            "/re/api/v1/rules/rule-1/action-types/send-email/actions",
        )
        self.assertEqual(json.loads(seen[0].content), body)

    async def test_patch_rule_cron_triggers_keeps_fixed_route(self):
        seen = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return httpx.Response(204, request=request)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            re = ReClient(KaaClient(base_url="https://example.test", client=http))
            await re.patch_rule_cron_triggers("rule-1", {"triggers": []})

        self.assertEqual(seen[0].method, "PATCH")
        self.assertEqual(
            seen[0].url.path,
            "/re/api/v1/rules/rule-1/trigger-types/cron/triggers",
        )
        self.assertEqual(json.loads(seen[0].content), {"triggers": []})

    async def test_count_alerts_by_type_uses_route_and_drops_unset_params(self):
        seen = []
        body = {"content": [{"type": "HIGH_TEMPERATURE", "count": 12}], "totalElements": 1}

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return httpx.Response(200, json=body, request=request)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            re = ReClient(KaaClient(base_url="https://example.test", client=http))
            result = await re.count_alerts_by_type(
                "ENDPOINT",
                state="ACTIVE",
                severity_level="CRITICAL,HIGH",
                from_started_at="2023-03-02T04:05:06",
                page=0,
                size=10,
            )

        self.assertEqual(result, body)
        self.assertEqual(seen[0].method, "GET")
        self.assertEqual(seen[0].url.path, "/re/api/v1/alerts/count-by-type")
        self.assertEqual(
            dict(seen[0].url.params),
            {
                "entityType": "ENDPOINT",
                "state": "ACTIVE",
                "severityLevel": "CRITICAL,HIGH",
                "fromStartedAt": "2023-03-02T04:05:06",
                "page": "0",
                "size": "10",
            },
        )


if __name__ == "__main__":
    unittest.main()
