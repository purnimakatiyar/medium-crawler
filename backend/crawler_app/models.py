# crawler/models.py
from django.db import models
from django.utils import timezone


class Tag(models.Model):
    """Model to store Medium tags"""
    name = models.CharField(max_length=255, unique=True, db_index=True)
    slug = models.SlugField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Tag'
        verbose_name_plural = 'Tags'
    
    def __str__(self):
        return self.name


class Blog(models.Model):
    """Model to store Medium blog posts"""
    title = models.CharField(max_length=500)
    creator_name = models.CharField(max_length=255)
    creator_username = models.CharField(max_length=255, blank=True, null=True)
    details = models.TextField()  # Subtitle/description
    content = models.TextField()
    url = models.URLField(max_length=1000, unique=True)
    published_date = models.DateTimeField(null=True, blank=True)
    reading_time = models.IntegerField(null=True, blank=True)  # in minutes
    claps = models.IntegerField(default=0)
    tags = models.ManyToManyField(Tag, related_name='blogs')
    crawled_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-published_date', '-crawled_at']
        verbose_name = 'Blog'
        verbose_name_plural = 'Blogs'
        indexes = [
            models.Index(fields=['-published_date']),
            models.Index(fields=['-crawled_at']),
        ]
    
    def __str__(self):
        return self.title


class Response(models.Model):
    """Model to store blog responses (comments)"""
    blog = models.ForeignKey(Blog, on_delete=models.CASCADE, related_name='responses')
    author_name = models.CharField(max_length=255)
    author_username = models.CharField(max_length=255, blank=True, null=True)
    content = models.TextField()
    claps = models.IntegerField(default=0)
    posted_date = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-posted_date', '-created_at']
        verbose_name = 'Response'
        verbose_name_plural = 'Responses'
    
    def __str__(self):
        return f"Response by {self.author_name} on {self.blog.title}"


class SearchHistory(models.Model):
    """Model to store search history"""
    tag_name = models.CharField(max_length=255, db_index=True)
    search_timestamp = models.DateTimeField(auto_now_add=True)
    blogs_found = models.IntegerField(default=0)
    crawl_duration = models.FloatField(null=True, blank=True)  # in seconds
    status = models.CharField(
        max_length=20,
        choices=[
            ('success', 'Success'),
            ('no_results', 'No Results'),
            ('error', 'Error')
        ],
        default='success'
    )
    error_message = models.TextField(blank=True, null=True)
    
    class Meta:
        ordering = ['-search_timestamp']
        verbose_name = 'Search History'
        verbose_name_plural = 'Search Histories'
    
    def __str__(self):
        return f"Search for '{self.tag_name}' at {self.search_timestamp}"


class CrawlSession(models.Model):
    """Model to track crawling sessions"""
    tag = models.ForeignKey(Tag, on_delete=models.CASCADE, related_name='crawl_sessions')
    session_id = models.CharField(max_length=100, unique=True)
    start_time = models.DateTimeField(auto_now_add=True)
    end_time = models.DateTimeField(null=True, blank=True)
    total_blogs = models.IntegerField(default=0)
    successful_crawls = models.IntegerField(default=0)
    failed_crawls = models.IntegerField(default=0)
    status = models.CharField(
        max_length=20,
        choices=[
            ('in_progress', 'In Progress'),
            ('completed', 'Completed'),
            ('failed', 'Failed')
        ],
        default='in_progress'
    )
    
    class Meta:
        ordering = ['-start_time']
        verbose_name = 'Crawl Session'
        verbose_name_plural = 'Crawl Sessions'
    
    def __str__(self):
        return f"Crawl session {self.session_id} for {self.tag.name}"
    
    def duration(self):
        """Calculate crawl duration"""
        if self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return None
