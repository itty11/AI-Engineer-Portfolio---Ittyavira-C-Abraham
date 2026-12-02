import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient


class ContactApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        cache.clear()

    def test_contact_message_management_requires_staff_authentication(self):
        response = self.client.get('/api/contact/messages/')
        self.assertIn(response.status_code, (401, 403))

        response = self.client.get('/api/contact/messages/not-an-object-id/')
        self.assertIn(response.status_code, (401, 403))

    def test_contact_submission_rejects_oversized_message(self):
        response = self.client.post(
            '/api/contact/',
            {
                'name': 'Portfolio visitor',
                'email': 'visitor@example.com',
                'message': 'x' * 5001,
            },
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_chat_rejects_oversized_message_without_calling_provider(self):
        with patch('contact.views.req.post') as provider:
            response = self.client.post(
                '/api/chat/',
                {'message': 'x' * 2001},
                format='json',
            )

        self.assertEqual(response.status_code, 400)
        provider.assert_not_called()

    def test_chat_does_not_return_provider_error_details(self):
        provider_response = type('ProviderResponse', (), {
            'ok': False,
            'status_code': 401,
            'text': 'secret provider diagnostics',
        })()
        with patch.dict(os.environ, {'GROQ_API_KEY': 'test-key'}):
            with patch('contact.views.req.post', return_value=provider_response):
                response = self.client.post(
                    '/api/chat/',
                    {'message': 'Hello'},
                    format='json',
                )

        self.assertEqual(response.status_code, 502)
        self.assertNotIn(b'secret provider diagnostics', response.content)

    def test_chat_requests_are_rate_limited(self):
        provider_response = type('ProviderResponse', (), {
            'ok': True,
            'json': lambda self: {'choices': [{'message': {'content': 'Hello!'}}]},
        })()
        with patch.dict(os.environ, {'GROQ_API_KEY': 'test-key'}):
            with patch('contact.views.req.post', return_value=provider_response) as provider:
                responses = [
                    self.client.post(
                        '/api/chat/',
                        {'message': f'Hello {index}'},
                        format='json',
                    )
                    for index in range(11)
                ]

        self.assertTrue(all(response.status_code == 200 for response in responses[:10]))
        self.assertEqual(responses[10].status_code, 429)
        self.assertEqual(provider.call_count, 10)

    def test_cors_is_limited_to_configured_frontend_origins(self):
        allowed = self.client.options(
            '/api/chat/',
            HTTP_ORIGIN='https://itty11.github.io',
            HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST',
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS='content-type',
        )
        denied = self.client.options(
            '/api/chat/',
            HTTP_ORIGIN='https://untrusted.example',
            HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST',
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS='content-type',
        )

        self.assertEqual(allowed['Access-Control-Allow-Origin'], 'https://itty11.github.io')
        self.assertNotIn('Access-Control-Allow-Origin', denied)
        self.assertNotIn('Access-Control-Allow-Credentials', allowed)

    @patch('contact.views.get_messages_collection')
    def test_valid_contact_submission_is_saved(self, get_collection):
        response = self.client.post(
            '/api/contact/',
            {
                'name': 'Portfolio visitor',
                'email': 'visitor@example.com',
                'message': 'Hello!',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        get_collection.return_value.insert_one.assert_called_once()

    @patch('contact.admin.get_messages_collection')
    def test_staff_can_view_mongodb_inbox(self, get_collection):
        user = get_user_model().objects.create_user(
            username='staff',
            password='test-password',
            is_staff=True,
        )
        self.client.force_login(user)
        get_collection.return_value.find.return_value.sort.return_value.limit.return_value = []

        response = self.client.get('/admin/contact/contactmessage/inbox/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'MongoDB contact inbox')
