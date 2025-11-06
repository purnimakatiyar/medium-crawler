# crawler/routing.py
from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    re_path(r'ws/crawl/(?P<session_id>[^/]+)/$', consumers.CrawlConsumer.as_asgi()),
]
