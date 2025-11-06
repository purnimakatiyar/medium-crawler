# crawler/scraper.py
import requests
from bs4 import BeautifulSoup
import time
import json
import re
from datetime import datetime
from typing import List, Dict, Optional
from urllib.parse import urljoin, quote


class MediumScraper:
    """
    Custom Medium scraper without external scraping libraries
    """
    
    BASE_URL = "https://medium.com"
    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1'
    }
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
    
    def search_tag(self, tag: str, limit: int = 10) -> List[Dict]:
        """
        Search Medium for articles with a specific tag
        Returns list of blog dictionaries
        """
        try:
            # Medium tag URL format
            tag_url = f"{self.BASE_URL}/tag/{quote(tag)}"
            
            response = self.session.get(tag_url, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extract article data from Medium's structure
            articles = self._extract_articles_from_page(soup, limit)
            
            # If no articles found, try alternative method
            if not articles:
                articles = self._extract_articles_alternative(tag, limit)
            
            return articles[:limit]
            
        except requests.RequestException as e:
            print(f"Error fetching tag '{tag}': {str(e)}")
            return []
    
    def _extract_articles_from_page(self, soup: BeautifulSoup, limit: int) -> List[Dict]:
        """Extract articles from Medium tag page"""
        articles = []
        
        # Medium uses various selectors, trying multiple approaches
        article_elements = soup.find_all('article', limit=limit * 2)
        
        if not article_elements:
            article_elements = soup.find_all('div', class_=re.compile(r'postArticle|streamItem'))
        
        for article in article_elements[:limit]:
            try:
                article_data = self._parse_article_preview(article)
                if article_data:
                    articles.append(article_data)
            except Exception as e:
                print(f"Error parsing article: {str(e)}")
                continue
        
        return articles
    
    def _parse_article_preview(self, article_element) -> Optional[Dict]:
        """Parse article preview from HTML element"""
        try:
            # Extract title
            title_elem = article_element.find(['h1', 'h2', 'h3'])
            title = title_elem.get_text(strip=True) if title_elem else "Untitled"
            
            # Extract link
            link_elem = article_element.find('a', href=re.compile(r'/@|/p/'))
            url = ""
            if link_elem and link_elem.get('href'):
                url = urljoin(self.BASE_URL, link_elem['href'])
            
            # Extract author
            author_elem = article_element.find('a', href=re.compile(r'/@'))
            author = author_elem.get_text(strip=True) if author_elem else "Unknown"
            
            # Extract description/subtitle
            desc_elem = article_element.find(['h4', 'p', 'div'], class_=re.compile(r'subtitle|description|excerpt'))
            if not desc_elem:
                # Try to find any paragraph
                desc_elem = article_element.find('p')
            description = desc_elem.get_text(strip=True) if desc_elem else ""
            
            # Extract reading time
            time_elem = article_element.find(string=re.compile(r'\d+\s*min'))
            reading_time = self._extract_reading_time(time_elem) if time_elem else None
            
            if not url:
                return None
            
            return {
                'title': title,
                'url': url,
                'creator_name': author,
                'details': description[:500],  # Limit description length
                'reading_time': reading_time
            }
        
        except Exception as e:
            print(f"Error in _parse_article_preview: {str(e)}")
            return None
    
    def _extract_articles_alternative(self, tag: str, limit: int) -> List[Dict]:
        """
        Alternative method to extract articles using Medium's search
        This is a fallback method
        """
        articles = []
        try:
            search_url = f"{self.BASE_URL}/search?q={quote(tag)}"
            response = self.session.get(search_url, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            article_elements = soup.find_all(['article', 'div'], limit=limit * 2)
            
            for elem in article_elements[:limit]:
                article_data = self._parse_article_preview(elem)
                if article_data:
                    articles.append(article_data)
        
        except Exception as e:
            print(f"Alternative extraction failed: {str(e)}")
        
        return articles
    
    def get_full_article(self, url: str) -> Dict:
        """
        Fetch full article content from URL
        """
        try:
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            article_data = {
                'url': url,
                'title': self._extract_title(soup),
                'creator_name': self._extract_author(soup),
                'creator_username': self._extract_author_username(soup),
                'details': self._extract_subtitle(soup),
                'content': self._extract_content(soup),
                'published_date': self._extract_publish_date(soup),
                'reading_time': self._extract_reading_time_from_page(soup),
                'claps': self._extract_claps(soup),
                'tags': self._extract_tags(soup)
            }
            
            return article_data
        
        except Exception as e:
            print(f"Error fetching article {url}: {str(e)}")
            return {}
    
    def _extract_title(self, soup: BeautifulSoup) -> str:
        """Extract article title"""
        title_elem = soup.find('h1')
        return title_elem.get_text(strip=True) if title_elem else "Untitled"
    
    def _extract_author(self, soup: BeautifulSoup) -> str:
        """Extract author name"""
        author_elem = soup.find('a', {'rel': 'author'})
        if not author_elem:
            author_elem = soup.find('a', href=re.compile(r'/@'))
        return author_elem.get_text(strip=True) if author_elem else "Unknown"
    
    def _extract_author_username(self, soup: BeautifulSoup) -> str:
        """Extract author username"""
        author_elem = soup.find('a', href=re.compile(r'/@'))
        if author_elem and author_elem.get('href'):
            username = author_elem['href'].split('/@')[-1].split('?')[0]
            return username
        return ""
    
    def _extract_subtitle(self, soup: BeautifulSoup) -> str:
        """Extract article subtitle/description"""
        subtitle_elem = soup.find('h2')
        if not subtitle_elem:
            subtitle_elem = soup.find('p')
        return subtitle_elem.get_text(strip=True)[:500] if subtitle_elem else ""
    
    def _extract_content(self, soup: BeautifulSoup) -> str:
        """Extract main article content"""
        # Try to find article body
        article_body = soup.find('article')
        if not article_body:
            article_body = soup.find('div', class_=re.compile(r'postArticle|article-content'))
        
        if article_body:
            # Remove script and style elements
            for element in article_body(['script', 'style', 'nav', 'header', 'footer']):
                element.decompose()
            
            paragraphs = article_body.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'])
            content = '\n\n'.join([p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True)])
            return content
        
        return ""
    
    def _extract_publish_date(self, soup: BeautifulSoup) -> Optional[datetime]:
        """Extract publication date"""
        time_elem = soup.find('time')
        if time_elem and time_elem.get('datetime'):
            try:
                return datetime.fromisoformat(time_elem['datetime'].replace('Z', '+00:00'))
            except:
                pass
        return None
    
    def _extract_reading_time(self, text: str) -> Optional[int]:
        """Extract reading time in minutes from text"""
        if text:
            match = re.search(r'(\d+)\s*min', str(text))
            if match:
                return int(match.group(1))
        return None
    
    def _extract_reading_time_from_page(self, soup: BeautifulSoup) -> Optional[int]:
        """Extract reading time from page"""
        time_elem = soup.find(string=re.compile(r'\d+\s*min\s*read'))
        return self._extract_reading_time(time_elem)
    
    def _extract_claps(self, soup: BeautifulSoup) -> int:
        """Extract number of claps"""
        clap_elem = soup.find(string=re.compile(r'\d+K?\s*clap'))
        if clap_elem:
            match = re.search(r'(\d+\.?\d*)K?', clap_elem)
            if match:
                value = float(match.group(1))
                if 'K' in clap_elem:
                    return int(value * 1000)
                return int(value)
        return 0
    
    def _extract_tags(self, soup: BeautifulSoup) -> List[str]:
        """Extract article tags"""
        tags = []
        tag_elements = soup.find_all('a', href=re.compile(r'/tag/'))
        for tag_elem in tag_elements[:10]:
            tag_text = tag_elem.get_text(strip=True)
            if tag_text:
                tags.append(tag_text)
        return tags
    
    def get_responses(self, article_url: str) -> List[Dict]:
        """
        Fetch responses/comments for an article
        Note: Medium requires authentication for responses, 
        so this is a simplified version
        """
        responses = []
        try:
            response = self.session.get(article_url, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Try to find response elements
            response_elements = soup.find_all('div', class_=re.compile(r'response|comment'))
            
            for resp_elem in response_elements[:20]:  # Limit to 20 responses
                author = resp_elem.find('a', href=re.compile(r'/@'))
                content = resp_elem.find('p')
                
                if author and content:
                    responses.append({
                        'author_name': author.get_text(strip=True),
                        'content': content.get_text(strip=True)[:1000],
                        'claps': 0
                    })
        
        except Exception as e:
            print(f"Error fetching responses: {str(e)}")
        
        return responses
    
    def suggest_tags(self, tag: str, available_tags: List[str]) -> List[str]:
        """
        Suggest similar tags based on Levenshtein distance
        """
        def levenshtein_distance(s1: str, s2: str) -> int:
            """Calculate Levenshtein distance between two strings"""
            if len(s1) < len(s2):
                return levenshtein_distance(s2, s1)
            
            if len(s2) == 0:
                return len(s1)
            
            previous_row = range(len(s2) + 1)
            for i, c1 in enumerate(s1):
                current_row = [i + 1]
                for j, c2 in enumerate(s2):
                    insertions = previous_row[j + 1] + 1
                    deletions = current_row[j] + 1
                    substitutions = previous_row[j] + (c1 != c2)
                    current_row.append(min(insertions, deletions, substitutions))
                previous_row = current_row
            
            return previous_row[-1]
        
        tag_lower = tag.lower()
        suggestions = []
        
        for available_tag in available_tags:
            available_tag_lower = available_tag.lower()
            distance = levenshtein_distance(tag_lower, available_tag_lower)
            
            # Suggest if distance is small relative to tag length
            if distance <= max(2, len(tag) // 3):
                suggestions.append((available_tag, distance))
        
        # Sort by distance and return top 5
        suggestions.sort(key=lambda x: x[1])
        return [tag for tag, _ in suggestions[:5]]
