# crawler/serializers.py
from rest_framework import serializers
from .models import Blog, Tag, Response, SearchHistory, CrawlSession


class TagSerializer(serializers.ModelSerializer):
    blog_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Tag
        fields = ['id', 'name', 'slug', 'blog_count', 'created_at']
    
    def get_blog_count(self, obj):
        return obj.blogs.count()


class ResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Response
        fields = ['id', 'author_name', 'author_username', 'content', 'claps', 'posted_date', 'created_at']


class BlogListSerializer(serializers.ModelSerializer):
    tags = TagSerializer(many=True, read_only=True)
    response_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Blog
        fields = [
            'id', 'title', 'creator_name', 'details', 'url',
            'reading_time', 'claps', 'published_date', 'tags',
            'response_count', 'crawled_at'
        ]
    
    def get_response_count(self, obj):
        return obj.responses.count()


class BlogDetailSerializer(serializers.ModelSerializer):
    tags = TagSerializer(many=True, read_only=True)
    responses = ResponseSerializer(many=True, read_only=True)
    
    class Meta:
        model = Blog
        fields = [
            'id', 'title', 'creator_name', 'creator_username',
            'details', 'content', 'url', 'published_date',
            'reading_time', 'claps', 'tags', 'responses',
            'crawled_at', 'updated_at'
        ]


class SearchHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = SearchHistory
        fields = [
            'id', 'tag_name', 'search_timestamp', 'blogs_found',
            'crawl_duration', 'status', 'error_message'
        ]


class CrawlSessionSerializer(serializers.ModelSerializer):
    tag_name = serializers.CharField(source='tag.name', read_only=True)
    duration = serializers.SerializerMethodField()
    
    class Meta:
        model = CrawlSession
        fields = [
            'id', 'session_id', 'tag_name', 'start_time', 'end_time',
            'total_blogs', 'successful_crawls', 'failed_crawls',
            'status', 'duration'
        ]
    
    def get_duration(self, obj):
        return obj.duration()
