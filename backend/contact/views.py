import logging
import os
from datetime import datetime, timezone

import requests as req
from bson import ObjectId
from django.core.exceptions import ImproperlyConfigured
from pymongo.errors import PyMongoError
from rest_framework import status
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, ScopedRateThrottle
from rest_framework.views import APIView

from .mongo import get_messages_collection
from .portfolio_context import PORTFOLIO_CONTEXT
from .serializers import ChatRequestSerializer, ContactSerializer


logger = logging.getLogger(__name__)


def serialize(doc):
    """Convert MongoDB document to JSON-safe dict."""
    doc['id'] = str(doc['_id'])
    sent_at = doc.get('sent_at')
    doc['sent_at'] = sent_at.isoformat() if isinstance(sent_at, datetime) else str(sent_at or '')
    del doc['_id']
    return doc


class ContactView(APIView):
    throttle_classes = [AnonRateThrottle, ScopedRateThrottle]
    throttle_scope = 'contact'

    def post(self, request):
        serializer = ContactSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        doc = {
            **serializer.validated_data,
            'sent_at': datetime.now(timezone.utc),
            'is_read': False,
        }

        try:
            get_messages_collection().insert_one(doc)
        except (ImproperlyConfigured, PyMongoError):
            logger.exception('Unable to save contact submission.')
            return Response(
                {'error': 'Unable to send your message right now. Please try again later.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            {'status': 'Message saved successfully.'},
            status=status.HTTP_201_CREATED,
        )


class ContactListView(APIView):
    """Return recent contact messages to authenticated staff."""
    permission_classes = [IsAdminUser]

    def get(self, request):
        docs = get_messages_collection().find().sort('sent_at', -1).limit(100)
        return Response([serialize(doc) for doc in docs])


class ContactDetailView(APIView):
    """Manage a contact message as authenticated staff."""
    permission_classes = [IsAdminUser]

    def get_message(self, pk):
        if not ObjectId.is_valid(pk):
            return None
        return get_messages_collection().find_one({'_id': ObjectId(pk)})

    def get(self, request, pk):
        doc = self.get_message(pk)
        if not doc:
            return Response({'error': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(serialize(doc))

    def patch(self, request, pk):
        if not ObjectId.is_valid(pk):
            return Response({'error': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        result = get_messages_collection().update_one(
            {'_id': ObjectId(pk)},
            {'$set': {'is_read': True}},
        )
        if not result.matched_count:
            return Response({'error': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response({'status': 'Marked as read.'})

    def delete(self, request, pk):
        if not ObjectId.is_valid(pk):
            return Response({'error': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        result = get_messages_collection().delete_one({'_id': ObjectId(pk)})
        if not result.deleted_count:
            return Response({'error': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChatView(APIView):
    throttle_classes = [AnonRateThrottle, ScopedRateThrottle]
    throttle_scope = 'chat'

    def post(self, request):
        serializer = ChatRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        groq_key = os.getenv('GROQ_API_KEY')
        if not groq_key:
            logger.error('GROQ_API_KEY is not configured.')
            return Response(
                {'error': 'The assistant is temporarily unavailable.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        payload = {
            'model': 'openai/gpt-oss-20b',
            'messages': [
                {
                    'role': 'system',
                    'content': f"""You are Ittyavira C Abraham's AI portfolio assistant.
Answer questions based ONLY on this information:

{PORTFOLIO_CONTEXT}

Rules:
- Be friendly, concise and professional
- Answer in 2-4 sentences max
- Speak in first person as Ittyavira
- If asked something not in the data say I don't have that info but you can contact me directly
- Never make up information""",
                },
                {'role': 'user', 'content': serializer.validated_data['message']},
            ],
            'max_tokens': 200,
            'temperature': 0.7,
        }
        headers = {
            'Authorization': f'Bearer {groq_key}',
            'Content-Type': 'application/json',
        }

        try:
            response = req.post(
                'https://api.groq.com/openai/v1/chat/completions',
                json=payload,
                headers=headers,
                timeout=30,
            )
        except req.Timeout:
            logger.warning('Groq request timed out.')
            return Response(
                {'error': 'The assistant took too long to respond. Please try again.'},
                status=status.HTTP_504_GATEWAY_TIMEOUT,
            )
        except req.RequestException:
            logger.exception('Unable to reach Groq.')
            return Response(
                {'error': 'The assistant is temporarily unavailable.'},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if not response.ok:
            logger.warning('Groq returned HTTP %s.', response.status_code)
            return Response(
                {'error': 'The assistant is temporarily unavailable.'},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        try:
            data = response.json()
        except ValueError:
            logger.warning('Groq returned invalid JSON.')
            return Response(
                {'error': 'The assistant returned an invalid response.'},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        choices = data.get('choices') if isinstance(data, dict) else None
        first_choice = choices[0] if isinstance(choices, list) and choices else None
        message = first_choice.get('message') if isinstance(first_choice, dict) else None
        reply = message.get('content') if isinstance(message, dict) else None
        if not isinstance(reply, str) or not reply.strip():
            logger.warning('Groq returned an empty or malformed completion.')
            return Response(
                {'error': 'The assistant returned an invalid response.'},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response({'reply': reply.strip()})
