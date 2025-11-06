# crawler/consumers.py
import json
from channels.generic.websocket import AsyncWebsocketConsumer


class CrawlConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for real-time crawl updates
    """
    
    async def connect(self):
        self.session_id = self.scope['url_route']['kwargs']['session_id']
        self.room_group_name = f'crawl_{self.session_id}'
        
        # Join room group
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        
        await self.accept()
        
        # Send connection confirmation
        await self.send(text_data=json.dumps({
            'type': 'connection',
            'message': 'Connected to crawl session',
            'session_id': self.session_id
        }))
    
    async def disconnect(self, close_code):
        # Leave room group
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )
    
    async def receive(self, text_data):
        """Receive message from WebSocket"""
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            if message_type == 'ping':
                await self.send(text_data=json.dumps({
                    'type': 'pong'
                }))
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Invalid JSON'
            }))
    
    async def crawl_progress(self, event):
        """Send crawl progress update"""
        await self.send(text_data=json.dumps({
            'type': 'progress',
            'data': event['data']
        }))
    
    async def blog_crawled(self, event):
        """Send newly crawled blog data"""
        await self.send(text_data=json.dumps({
            'type': 'blog',
            'data': event['data']
        }))
    
    async def crawl_complete(self, event):
        """Send crawl completion message"""
        await self.send(text_data=json.dumps({
            'type': 'complete',
            'data': event['data']
        }))
