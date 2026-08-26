import unittest

from kaa_rest_client.re_models import (
    ReResponse,
    Secret,
    SecretList,
    SecretUpsertRequest,
)


SECRET_PAYLOAD = {
    "key": "MY_SECRET",
    "value": "fxMukYtUvH2MP27WoShdQv9PxlaMIFZd",
    "createdAt": "2023-06-30T12:30:54.540Z",
    "updatedAt": "2023-06-30T12:30:54.541Z",
}


class ReModelTests(unittest.TestCase):
    def test_secret_values_are_redacted_from_representations(self):
        request = SecretUpsertRequest(key="MY_SECRET", value="top-secret-value")
        secret = Secret.from_dict({
            **SECRET_PAYLOAD,
            "value": "top-secret-value",
        })
        secret_list = SecretList(content=[secret], total_elements=1)
        response = ReResponse(data=secret_list, status_code=200)

        for value in (request, secret, secret_list, response):
            self.assertNotIn("top-secret-value", repr(value))

    def test_secret_request_rejects_non_string_fields(self):
        with self.assertRaisesRegex(TypeError, "value must be str"):
            SecretUpsertRequest(key="MY_SECRET", value=123)

    def test_secret_response_rejects_non_string_fields(self):
        with self.assertRaisesRegex(TypeError, "createdAt must be str"):
            Secret.from_dict({**SECRET_PAYLOAD, "createdAt": None})

    def test_secret_list_rejects_malformed_collection_fields(self):
        with self.assertRaisesRegex(TypeError, "content must be a list"):
            SecretList.from_dict({"content": {}, "totalElements": 0})
        with self.assertRaisesRegex(TypeError, "content items must be mappings"):
            SecretList.from_dict({"content": ["invalid"], "totalElements": 1})
        with self.assertRaisesRegex(TypeError, "totalElements must be int"):
            SecretList.from_dict({"content": [], "totalElements": "0"})

    def test_secret_upsert_request_uses_openapi_request_shape(self):
        result = SecretUpsertRequest(
            key="MY_SECRET",
            value="fxMukYtUvH2MP27WoShdQv9PxlaMIFZd",
        ).to_payload()

        self.assertEqual(result, {
            "key": "MY_SECRET",
            "value": "fxMukYtUvH2MP27WoShdQv9PxlaMIFZd",
        })

    def test_secret_uses_openapi_response_shape(self):
        result = Secret.from_dict(SECRET_PAYLOAD)

        self.assertEqual(result.key, "MY_SECRET")
        self.assertEqual(result.value, "fxMukYtUvH2MP27WoShdQv9PxlaMIFZd")
        self.assertEqual(result.created_at, "2023-06-30T12:30:54.540Z")
        self.assertEqual(result.updated_at, "2023-06-30T12:30:54.541Z")

    def test_secret_list_parses_content_and_total(self):
        result = SecretList.from_dict({
            "content": [SECRET_PAYLOAD],
            "totalElements": 1,
        })

        self.assertEqual(result.total_elements, 1)
        self.assertEqual(result.content, [Secret.from_dict(SECRET_PAYLOAD)])

    def test_re_response_normalizes_headers_and_exposes_location(self):
        result = ReResponse(
            data=None,
            status_code=201,
            headers={"Location": "/re/api/v1/secrets/secret-1"},
        )

        self.assertEqual(result.location, "/re/api/v1/secrets/secret-1")
        self.assertEqual(result.headers, {
            "location": "/re/api/v1/secrets/secret-1",
        })


if __name__ == "__main__":
    unittest.main()
