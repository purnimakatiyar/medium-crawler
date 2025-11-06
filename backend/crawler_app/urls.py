# crawler/urls.py
from django.urls import path
from . import views

app_name = 'crawler_app'

urlpatterns = [
    path('', views.index, name='index'),
    path('crawl/start/', views.start_crawl, name='start_crawl'),
    path('crawl/status/<str:session_id>/', views.get_crawl_status, name='crawl_status'),
    path('blog/<int:blog_id>/', views.get_blog_detail, name='blog_detail'),
    path('history/', views.search_history, name='search_history'),
    path('tags/', views.get_tags, name='get_tags'),
    path('tags/suggest/', views.suggest_tags, name='suggest_tags'),
    path('blogs/tag/<str:tag_name>/', views.get_blogs_by_tag, name='blogs_by_tag'),
]
