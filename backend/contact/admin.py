# contact/admin.py
import logging

from django.contrib import admin
from django.contrib import messages
from django.core.exceptions import ImproperlyConfigured
from django.template.response import TemplateResponse
from django.urls import path
from pymongo.errors import PyMongoError

from .mongo import get_messages_collection
from .models import ContactMessage


logger = logging.getLogger(__name__)


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display   = ('name', 'email', 'sent_at', 'is_read')
    list_filter    = ('is_read',)
    search_fields  = ('name', 'email', 'message')
    readonly_fields = ('name', 'email', 'message', 'sent_at')
    ordering       = ('-sent_at',)

    # Mark selected messages as read from admin
    actions = ['mark_as_read']

    def get_urls(self):
        custom_urls = [
            path(
                'inbox/',
                self.admin_site.admin_view(self.mongo_inbox),
                name='contact_contactmessage_mongo_inbox',
            ),
        ]
        return custom_urls + super().get_urls()

    def mongo_inbox(self, request):
        try:
            documents = get_messages_collection().find().sort('sent_at', -1).limit(100)
            contact_messages = []
            for document in documents:
                document['id'] = str(document.pop('_id'))
                contact_messages.append(document)
            error = None
        except (ImproperlyConfigured, PyMongoError):
            logger.exception('Unable to load the MongoDB contact inbox.')
            messages.error(request, 'Unable to load contact messages. Check the MongoDB connection.')
            contact_messages = []
            error = True

        context = {
            **self.admin_site.each_context(request),
            'opts': self.model._meta,
            'title': 'MongoDB contact inbox',
            'contact_messages': contact_messages,
            'load_error': error,
        }
        return TemplateResponse(
            request,
            'admin/contact/contactmessage/mongo_messages.html',
            context,
        )

    def mark_as_read(self, request, queryset):
        queryset.update(is_read=True)
    mark_as_read.short_description = 'Mark selected messages as read'