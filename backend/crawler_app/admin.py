# crawler/admin.py
from django.contrib import admin
from .models import Blog, Tag, Response, SearchHistory, CrawlSession


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'blog_count', 'created_at']
    search_fields = ['name', 'slug']
    readonly_fields = ['created_at', 'updated_at']
    
    def blog_count(self, obj):
        return obj.blogs.count()
    blog_count.short_description = 'Blog Count'


@admin.register(Blog)
class BlogAdmin(admin.ModelAdmin):
    list_display = ['title', 'creator_name', 'reading_time', 'claps', 'published_date', 'crawled_at']
    list_filter = ['published_date', 'crawled_at', 'tags']
    search_fields = ['title', 'creator_name', 'creator_username', 'content']
    readonly_fields = ['crawled_at', 'updated_at', 'url']
    filter_horizontal = ['tags']
    date_hierarchy = 'published_date'
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'url', 'creator_name', 'creator_username')
        }),
        ('Content', {
            'fields': ('details', 'content')
        }),
        ('Metadata', {
            'fields': ('published_date', 'reading_time', 'claps', 'tags')
        }),
        ('System', {
            'fields': ('crawled_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(Response)
class ResponseAdmin(admin.ModelAdmin):
    list_display = ['blog', 'author_name', 'claps', 'posted_date', 'created_at']
    list_filter = ['posted_date', 'created_at']
    search_fields = ['author_name', 'author_username', 'content', 'blog__title']
    readonly_fields = ['created_at']
    
    fieldsets = (
        ('Blog Information', {
            'fields': ('blog',)
        }),
        ('Author', {
            'fields': ('author_name', 'author_username')
        }),
        ('Content', {
            'fields': ('content', 'claps', 'posted_date')
        }),
        ('System', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )


@admin.register(SearchHistory)
class SearchHistoryAdmin(admin.ModelAdmin):
    list_display = ['tag_name', 'blogs_found', 'status', 'crawl_duration', 'search_timestamp']
    list_filter = ['status', 'search_timestamp']
    search_fields = ['tag_name', 'error_message']
    readonly_fields = ['search_timestamp']
    
    def get_readonly_fields(self, request, obj=None):
        if obj:  # Editing existing object
            return self.readonly_fields + ['tag_name', 'blogs_found', 'crawl_duration', 'status']
        return self.readonly_fields


@admin.register(CrawlSession)
class CrawlSessionAdmin(admin.ModelAdmin):
    list_display = ['session_id', 'tag', 'status', 'successful_crawls', 'failed_crawls', 'start_time', 'duration_display']
    list_filter = ['status', 'start_time']
    search_fields = ['session_id', 'tag__name']
    readonly_fields = ['session_id', 'start_time', 'end_time', 'duration_display']
    
    fieldsets = (
        ('Session Information', {
            'fields': ('session_id', 'tag', 'status')
        }),
        ('Progress', {
            'fields': ('total_blogs', 'successful_crawls', 'failed_crawls')
        }),
        ('Timing', {
            'fields': ('start_time', 'end_time', 'duration_display')
        }),
    )
    
    def duration_display(self, obj):
        duration = obj.duration()
        if duration:
            return f"{duration:.2f} seconds"
        return "In progress"
    duration_display.short_description = 'Duration'
    
    def get_readonly_fields(self, request, obj=None):
        if obj:
            return self.readonly_fields + ['tag']
        return self.readonly_fields
