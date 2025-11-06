# crawler/views.py
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.db.models import Q
from rest_framework.decorators import api_view
from rest_framework.response import Response as DRFResponse
from rest_framework import status
import json
import time
from datetime import datetime, timedelta
import uuid

from .models import Blog, Tag, Response, SearchHistory, CrawlSession
from .scraper import MediumScraper


@api_view(['GET'])
def index(request):
    """Home page"""
    return render(request, 'index.html')


@api_view(['POST'])
def start_crawl(request):
    """
    Start crawling process for a given tag
    Returns session ID for tracking progress
    """
    try:
        data = request.data
        tag_name = data.get('tag', '').strip().lower()
        
        if not tag_name:
            return DRFResponse({
                'error': 'Tag name is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Generate session ID
        session_id = str(uuid.uuid4())
        
        # Get or create tag
        tag, created = Tag.objects.get_or_create(
            name=tag_name,
            defaults={'slug': tag_name.replace(' ', '-')}
        )
        
        # Create crawl session
        crawl_session = CrawlSession.objects.create(
            tag=tag,
            session_id=session_id,
            status='in_progress'
        )
        
        # Create search history entry
        search_history = SearchHistory.objects.create(
            tag_name=tag_name,
            status='success'
        )
        
        # Start async crawling (using threading for now)
        import threading
        thread = threading.Thread(
            target=crawl_blogs_sync,
            args=(tag_name, session_id, crawl_session.id, search_history.id)
        )
        thread.daemon = True
        thread.start()
        
        return DRFResponse({
            'session_id': session_id,
            'tag': tag_name,
            'message': 'Crawling started'
        }, status=status.HTTP_200_OK)
    
    except Exception as e:
        return DRFResponse({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


def crawl_blogs_sync(tag_name, session_id, crawl_session_id, search_history_id):
    """
    Synchronous function to crawl blogs
    This runs in a separate thread
    """
    from channels.layers import get_channel_layer
    from asgiref.sync import async_to_sync
    
    channel_layer = get_channel_layer()
    scraper = MediumScraper()
    
    start_time = time.time()
    
    try:
        # Get crawl session
        crawl_session = CrawlSession.objects.get(id=crawl_session_id)
        search_history = SearchHistory.objects.get(id=search_history_id)
        
        # Search for articles
        articles = scraper.search_tag(tag_name, limit=10)
        
        if not articles:
            # No articles found - suggest tags
            all_tags = Tag.objects.values_list('name', flat=True)
            suggestions = scraper.suggest_tags(tag_name, list(all_tags))
            
            crawl_session.status = 'completed'
            crawl_session.end_time = timezone.now()
            crawl_session.save()
            
            search_history.status = 'no_results'
            search_history.blogs_found = 0
            search_history.crawl_duration = time.time() - start_time
            search_history.save()
            
            # Send no results message
            if channel_layer:
                async_to_sync(channel_layer.group_send)(
                    f'crawl_{session_id}',
                    {
                        'type': 'crawl_complete',
                        'data': {
                            'status': 'no_results',
                            'suggestions': suggestions,
                            'message': 'No blogs found for this tag'
                        }
                    }
                )
            
            return
        
        crawl_session.total_blogs = len(articles)
        crawl_session.save()
        
        # Crawl each article
        for idx, article_preview in enumerate(articles, 1):
            try:
                # Send progress update
                if channel_layer:
                    async_to_sync(channel_layer.group_send)(
                        f'crawl_{session_id}',
                        {
                            'type': 'crawl_progress',
                            'data': {
                                'index': idx,
                                'total': len(articles),
                                'status': 'crawling'
                            }
                        }
                    )
                
                # Get full article details
                full_article = scraper.get_full_article(article_preview['url'])
                
                if not full_article:
                    crawl_session.failed_crawls += 1
                    crawl_session.save()
                    continue
                
                # Merge preview and full data
                article_data = {**article_preview, **full_article}
                
                # Get or create blog
                blog, created = Blog.objects.get_or_create(
                    url=article_data['url'],
                    defaults={
                        'title': article_data.get('title', 'Untitled'),
                        'creator_name': article_data.get('creator_name', 'Unknown'),
                        'creator_username': article_data.get('creator_username', ''),
                        'details': article_data.get('details', ''),
                        'content': article_data.get('content', ''),
                        'published_date': article_data.get('published_date'),
                        'reading_time': article_data.get('reading_time'),
                        'claps': article_data.get('claps', 0),
                    }
                )
                
                # Add tags
                tag_obj, _ = Tag.objects.get_or_create(
                    name=tag_name,
                    defaults={'slug': tag_name.replace(' ', '-')}
                )
                blog.tags.add(tag_obj)
                
                # Add additional tags from article
                for tag in article_data.get('tags', []):
                    if tag:
                        tag_obj, _ = Tag.objects.get_or_create(
                            name=tag.lower(),
                            defaults={'slug': tag.lower().replace(' ', '-')}
                        )
                        blog.tags.add(tag_obj)
                
                # Get responses
                responses = scraper.get_responses(article_data['url'])
                for resp in responses:
                    Response.objects.get_or_create(
                        blog=blog,
                        author_name=resp['author_name'],
                        content=resp['content'],
                        defaults={
                            'claps': resp.get('claps', 0)
                        }
                    )
                
                crawl_session.successful_crawls += 1
                crawl_session.save()
                
                # Send blog data to frontend
                if channel_layer:
                    blog_data = {
                        'id': blog.id,
                        'title': blog.title,
                        'creator_name': blog.creator_name,
                        'details': blog.details,
                        'url': blog.url,
                        'reading_time': blog.reading_time,
                        'claps': blog.claps,
                        'published_date': blog.published_date.isoformat() if blog.published_date else None,
                        'tags': [t.name for t in blog.tags.all()],
                        'response_count': blog.responses.count()
                    }
                    
                    async_to_sync(channel_layer.group_send)(
                        f'crawl_{session_id}',
                        {
                            'type': 'blog_crawled',
                            'data': {
                                'blog': blog_data,
                                'index': idx,
                                'total': len(articles)
                            }
                        }
                    )
                
                # Small delay to avoid rate limiting
                time.sleep(1)
            
            except Exception as e:
                print(f"Error crawling article: {str(e)}")
                crawl_session.failed_crawls += 1
                crawl_session.save()
                continue
        
        # Complete crawl session
        crawl_session.status = 'completed'
        crawl_session.end_time = timezone.now()
        crawl_session.save()
        
        # Update search history
        search_history.blogs_found = crawl_session.successful_crawls
        search_history.crawl_duration = time.time() - start_time
        search_history.save()
        
        # Send completion message
        if channel_layer:
            async_to_sync(channel_layer.group_send)(
                f'crawl_{session_id}',
                {
                    "type": "crawl_complete",
                    "status": "completed",
                    "total": crawl_session.total_blogs,
                    "successful": crawl_session.successful_crawls,
                    "failed": crawl_session.failed_crawls,
                    "duration": crawl_session.duration()
                }
            )
    
    except Exception as e:
        print(f"Error in crawl_blogs_sync: {str(e)}")
        try:
            crawl_session = CrawlSession.objects.get(id=crawl_session_id)
            crawl_session.status = 'failed'
            crawl_session.end_time = timezone.now()
            crawl_session.save()
            
            search_history = SearchHistory.objects.get(id=search_history_id)
            search_history.status = 'error'
            search_history.error_message = str(e)
            search_history.crawl_duration = time.time() - start_time
            search_history.save()
        except:
            pass


@api_view(['GET'])
def get_crawl_status(request, session_id):
    """Get status of a crawl session"""
    try:
        crawl_session = CrawlSession.objects.get(session_id=session_id)
        
        # Get blogs from this session (approximate by time)
        blogs = Blog.objects.filter(
            tags__in=[crawl_session.tag],
            crawled_at__gte=crawl_session.start_time
        ).distinct()[:crawl_session.successful_crawls]
        
        blog_list = [{
            'id': blog.id,
            'title': blog.title,
            'creator_name': blog.creator_name,
            'details': blog.details,
            'url': blog.url,
            'reading_time': blog.reading_time,
            'claps': blog.claps,
            'published_date': blog.published_date.isoformat() if blog.published_date else None,
            'tags': [t.name for t in blog.tags.all()],
            'response_count': blog.responses.count()
        } for blog in blogs]
        
        return DRFResponse({
            'session_id': session_id,
            'status': crawl_session.status,
            'total_blogs': crawl_session.total_blogs,
            'successful_crawls': crawl_session.successful_crawls,
            'failed_crawls': crawl_session.failed_crawls,
            'duration': crawl_session.duration(),
            'blogs': blog_list
        }, status=status.HTTP_200_OK)
    
    except CrawlSession.DoesNotExist:
        return DRFResponse({
            'error': 'Session not found'
        }, status=status.HTTP_404_NOT_FOUND)


@api_view(['GET'])
def get_blog_detail(request, blog_id):
    """Get detailed information about a blog"""
    try:
        blog = Blog.objects.get(id=blog_id)
        
        responses = [{
            'id': resp.id,
            'author_name': resp.author_name,
            'author_username': resp.author_username,
            'content': resp.content,
            'claps': resp.claps,
            'posted_date': resp.posted_date.isoformat() if resp.posted_date else None
        } for resp in blog.responses.all()]
        
        blog_data = {
            'id': blog.id,
            'title': blog.title,
            'creator_name': blog.creator_name,
            'creator_username': blog.creator_username,
            'details': blog.details,
            'content': blog.content,
            'url': blog.url,
            'published_date': blog.published_date.isoformat() if blog.published_date else None,
            'reading_time': blog.reading_time,
            'claps': blog.claps,
            'tags': [{'id': t.id, 'name': t.name} for t in blog.tags.all()],
            'responses': responses,
            'crawled_at': blog.crawled_at.isoformat()
        }
        
        return DRFResponse(blog_data, status=status.HTTP_200_OK)
    
    except Blog.DoesNotExist:
        return DRFResponse({
            'error': 'Blog not found'
        }, status=status.HTTP_404_NOT_FOUND)


@api_view(['GET'])
def search_history(request):
    """Get search history"""
    try:
        limit = int(request.GET.get('limit', 20))
        
        history = SearchHistory.objects.all()[:limit]
        
        history_data = [{
            'id': h.id,
            'tag_name': h.tag_name,
            'search_timestamp': h.search_timestamp.isoformat(),
            'blogs_found': h.blogs_found,
            'crawl_duration': h.crawl_duration,
            'status': h.status
        } for h in history]
        
        return DRFResponse({
            'history': history_data,
            'count': len(history_data)
        }, status=status.HTTP_200_OK)
    
    except Exception as e:
        return DRFResponse({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def get_tags(request):
    """Get all available tags"""
    try:
        tags = Tag.objects.all().order_by('-created_at')[:100]
        
        tag_data = [{
            'id': tag.id,
            'name': tag.name,
            'blog_count': tag.blogs.count()
        } for tag in tags]
        
        return DRFResponse({
            'tags': tag_data,
            'count': len(tag_data)
        }, status=status.HTTP_200_OK)
    
    except Exception as e:
        return DRFResponse({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def suggest_tags(request):
    """Suggest similar tags"""
    try:
        data = request.data
        tag_name = data.get('tag', '').strip().lower()
        
        if not tag_name:
            return DRFResponse({
                'error': 'Tag name is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        scraper = MediumScraper()
        all_tags = Tag.objects.values_list('name', flat=True)
        suggestions = scraper.suggest_tags(tag_name, list(all_tags))
        
        return DRFResponse({
            'suggestions': suggestions
        }, status=status.HTTP_200_OK)
    
    except Exception as e:
        return DRFResponse({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def get_blogs_by_tag(request, tag_name):
    """Get all blogs for a specific tag with pagination"""
    try:
        page = int(request.GET.get('page', 1))
        page_size = 10
        offset = (page - 1) * page_size
        
        tag = Tag.objects.get(name=tag_name.lower())
        blogs = tag.blogs.all()[offset:offset + page_size]
        
        blog_list = [{
            'id': blog.id,
            'title': blog.title,
            'creator_name': blog.creator_name,
            'details': blog.details,
            'url': blog.url,
            'reading_time': blog.reading_time,
            'claps': blog.claps,
            'published_date': blog.published_date.isoformat() if blog.published_date else None,
            'response_count': blog.responses.count()
        } for blog in blogs]
        
        return DRFResponse({
            'tag': tag_name,
            'blogs': blog_list,
            'page': page,
            'has_next': tag.blogs.count() > offset + page_size
        }, status=status.HTTP_200_OK)
    
    except Tag.DoesNotExist:
        return DRFResponse({
            'error': 'Tag not found'
        }, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return DRFResponse({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
