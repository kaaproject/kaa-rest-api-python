import unittest

from kaa_rest_client.re_models import ActionType, TriggerType


class ReTypeTests(unittest.TestCase):
    def test_types_are_exported_from_package_root(self):
        from kaa_rest_client import (
            ActionType as ExportedActionType,
            TriggerType as ExportedTriggerType,
        )

        self.assertIs(ExportedActionType, ActionType)
        self.assertIs(ExportedTriggerType, TriggerType)

    def test_action_type_contains_every_openapi_action_path(self):
        self.assertEqual(
            {member.value for member in ActionType},
            {
                "alert-activation",
                "alert-resolution",
                "command-invocation",
                "data-sample",
                "metadata-update",
                "rule-execution",
                "send-email",
                "time-series",
                "webhook",
            },
        )

    def test_trigger_type_contains_every_openapi_trigger_path(self):
        self.assertEqual(
            {member.value for member in TriggerType},
            {
                "alert-lifecycle-event",
                "cron",
                "endpoint-command-dispatched",
                "endpoint-command-result-received",
                "endpoint-config-updated",
                "endpoint-data-samples-received",
                "endpoint-metadata-updated",
                "endpoint-time-series-updated",
            },
        )

    def test_type_members_are_usable_as_strings(self):
        self.assertEqual(ActionType.WEBHOOK, "webhook")
        self.assertEqual(TriggerType.CRON, "cron")


if __name__ == "__main__":
    unittest.main()
