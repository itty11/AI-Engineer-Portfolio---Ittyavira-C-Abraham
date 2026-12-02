# contact/mongo.py
import certifi
from pymongo import MongoClient
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

_client = None

def get_db():
    global _client
    if _client is None:
        if not settings.MONGO_URI:
            raise ImproperlyConfigured('MONGO_URI must be configured.')
        _client = MongoClient(
            settings.MONGO_URI,
            tls=True,
            tlsCAFile=certifi.where(),
            serverSelectionTimeoutMS=10000,
            connectTimeoutMS=10000,
            socketTimeoutMS=10000,
            retryWrites=True,
        )
    return _client[settings.MONGO_DB_NAME]

def get_messages_collection():
    return get_db()['contact_messages']