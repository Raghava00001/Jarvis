"""
News Handler - Headlines & News
Voice-optimized RSS news delivery
"""

import logging
_log = logging.getLogger(__name__)
from jarvis.core.paths import user_data_dir

import requests
from jarvis.core.rss import parse_rss_items, google_news_search_url
import json
from datetime import datetime, timedelta


class NewsHandler:
    """Handles news fetching and delivery - Enhanced with Hacker News"""

    MAX_HEADLINE_LENGTH = 140
    
    # Hacker News API endpoints (from Materialistic reference)
    HN_API_BASE = "https://hacker-news.firebaseio.com/v0"

    def __init__(self, perception):
        _log.info("[NEWS] Initializing Enhanced News Handler...")
        self.perception = perception

        self.data_dir = user_data_dir()
        self.data_dir.mkdir(exist_ok=True)

        self.cache_file = self.data_dir / "news_cache.json"
        self.cache_duration = timedelta(hours=1)

        # Google News RSS categories
        self.categories = {
            "general": "https://news.google.com/rss",
            "technology": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGRqTVhZU0FtVnVHZ0pWVXlnQVAB",
            "sports": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRFp1ZEdvU0FtVnVHZ0pWVXlnQVAB",
            "business": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB",
            "entertainment": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRFZxYUdjU0FtVnVHZ0pWVXlnQVAB",
            "politics": "https://news.google.com/rss/topics/CAAqIQgKIhtDQkFTRGdvSUwyMHZNRE5qY285M0FtVnVLQUFQAQ",
            "economics": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB",
            "economy": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB",
            "world": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB",
            "global": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB",
            # NEW: Hacker News categories
            "tech": "hackernews_top",
            "hacker": "hackernews_top",
            "hackernews": "hackernews_top",
            "startups": "hackernews_top",
            "ask": "hackernews_ask",
            "show": "hackernews_show"
        }

        _log.info("[NEWS] Enhanced Handler Ready (with Hacker News)")

    def _load_cache(self):
        if self.cache_file.exists():
            try:
                with open(self.cache_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save_cache(self, cache):
        with open(self.cache_file, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2)

    def _get_cached_news(self, category):
        cache = self._load_cache()
        if category in cache:
            ts = datetime.fromisoformat(cache[category]["timestamp"])
            if datetime.now() - ts < self.cache_duration:
                return cache[category]["items"]
        return None

    def get_headlines(self, count=5, category="general"):
        cached = self._get_cached_news(category)
        if cached and len(cached) >= count:   # 3 cached, 8 asked for: fetch again
            self._speak_headlines(cached[:count], category)
            return True

        # Check if Hacker News category
        url_or_type = self.categories.get(category, self.categories["general"])
        
        if url_or_type.startswith("hackernews_"):
            return self._get_hacker_news(count, url_or_type.replace("hackernews_", ""), category)
        
        # Regular Google News RSS
        try:
            response = requests.get(url_or_type, timeout=8)
            if response.status_code != 200:
                raise RuntimeError("Bad response")

            items = parse_rss_items(response.content, limit=count)

            headlines = []
            for item in items:
                title = item.title.text.strip()
                title = self._clean_title(title)
                headlines.append({"title": title})

            cache = self._load_cache()
            cache[category] = {
                "timestamp": datetime.now().isoformat(),
                "items": headlines
            }
            self._save_cache(cache)

            self._speak_headlines(headlines, category)
            return True

        except Exception as e:
            _log.warning(f"ERROR: News error: {e}")
            self.perception.speak("Unable to fetch news right now, sir.")
            return False

    def _get_hacker_news(self, count, hn_type, category):
        """Fetch news from Hacker News API (Materialistic style)"""
        try:
            # Get story IDs
            if hn_type == "top":
                url = f"{self.HN_API_BASE}/topstories.json"
            elif hn_type == "ask":
                url = f"{self.HN_API_BASE}/askstories.json"
            elif hn_type == "show":
                url = f"{self.HN_API_BASE}/showstories.json"
            else:
                url = f"{self.HN_API_BASE}/topstories.json"
            
            response = requests.get(url, timeout=8)
            story_ids = response.json()[:count]
            
            headlines = []
            for story_id in story_ids:
                item_url = f"{self.HN_API_BASE}/item/{story_id}.json"
                item_response = requests.get(item_url, timeout=5)
                item = item_response.json()
                
                if item and 'title' in item:
                    title = self._clean_title(item['title'])
                    score = item.get('score', 0)
                    headlines.append({
                        "title": title,
                        "score": score,
                        "url": item.get('url', '')
                    })
            
            # Cache results
            cache = self._load_cache()
            cache[category] = {
                "timestamp": datetime.now().isoformat(),
                "items": headlines
            }
            self._save_cache(cache)
            
            self._speak_headlines(headlines, f"Hacker News {hn_type}")
            return True
            
        except Exception as e:
            _log.warning(f"[NEWS] Hacker News error: {e}")
            self.perception.speak("Unable to fetch Hacker News right now, sir.")
            return False

    def search_items(self, keyword, count=8, days=30):
        """Recent articles about a topic, newest first, as data (nothing is spoken).

        Returns [{'title', 'source', 'date', 'age_days'}]; [] if none or offline.
        """
        from email.utils import parsedate_to_datetime
        query = f"{keyword} when:{days}d" if days else keyword
        response = requests.get(google_news_search_url(query), timeout=8)
        if response.status_code != 200:
            raise RuntimeError(f"News search failed ({response.status_code})")
        out = []
        now = datetime.now().astimezone()
        for item in parse_rss_items(response.content, limit=count * 2):
            title = self._clean_title((item.title.text if item.title else "").strip())
            if not title:
                continue
            source = (item.source.text if item.source else "").strip()
            # Google appends " - Source" to titles; keep the source separately
            if source and title.endswith(f" - {source}"):
                title = title[: -len(source) - 3].rstrip()
            date, age = "", None
            try:
                when = parsedate_to_datetime(item.pubDate.text)
                date, age = when.strftime("%d %b %Y"), max(0, (now - when).days)
            except Exception:
                _log.debug("Ignored error", exc_info=True)
            out.append({"title": title, "source": source, "date": date, "age_days": age})
        out.sort(key=lambda a: a["age_days"] if a["age_days"] is not None else 9999)
        return out[:count]

    def search_news(self, keyword, count=5):
        """Search news by keyword (Flutter NewsApp style)"""
        try:
            headlines = [{"title": a["title"]} for a in self.search_items(keyword, count)]

            if headlines:
                self.perception.speak(f"Here are {len(headlines)} results for {keyword}, sir.")
                for i, h in enumerate(headlines, 1):
                    self.perception.speak(f"{i}: {h['title']}")
                return True
            else:
                self.perception.speak(f"No news found for {keyword}, sir.")
                return False
                
        except Exception as e:
            _log.warning(f"[NEWS] Search error: {e}")
            self.perception.speak(f"Unable to search news for {keyword}, sir.")
            return False

    def get_news(self, category="general", count=5):
        """Unified method for getting news - returns data dict"""
        cached = self._get_cached_news(category)
        if cached and len(cached) >= count:
            return {"items": [h['title'] for h in cached[:count]]}
        
        # Fetch fresh
        url_or_type = self.categories.get(category, self.categories["general"])
        
        if url_or_type.startswith("hackernews_"):
            return self._get_hacker_news_data(count, url_or_type.replace("hackernews_", ""))
        
        try:
            response = requests.get(url_or_type, timeout=8)
            items = parse_rss_items(response.content, limit=count)
            headlines = [self._clean_title(item.title.text.strip()) for item in items]
            
            # Cache
            cache = self._load_cache()
            cache[category] = {
                "timestamp": datetime.now().isoformat(),
                "items": [{"title": h} for h in headlines]
            }
            self._save_cache(cache)
            
            return {"items": headlines}
        except Exception:
            return {"items": []}

    def _get_hacker_news_data(self, count, hn_type):
        """Get Hacker News as data dict"""
        try:
            if hn_type == "top":
                url = f"{self.HN_API_BASE}/topstories.json"
            elif hn_type == "ask":
                url = f"{self.HN_API_BASE}/askstories.json"
            else:
                url = f"{self.HN_API_BASE}/topstories.json"
            
            response = requests.get(url, timeout=8)
            story_ids = response.json()[:count]
            
            headlines = []
            for story_id in story_ids[:count]:
                item_url = f"{self.HN_API_BASE}/item/{story_id}.json"
                item = requests.get(item_url, timeout=5).json()
                if item and 'title' in item:
                    headlines.append(self._clean_title(item['title']))
            
            return {"items": headlines}
        except Exception:
            return {"items": []}

    def _clean_title(self, title):
        title = title.replace("&apos;", "'").replace("&quot;", '"')
        if len(title) > self.MAX_HEADLINE_LENGTH:
            title = title[:self.MAX_HEADLINE_LENGTH].rsplit(" ", 1)[0] + "..."
        return title

    def _speak_headlines(self, headlines, category):
        self.perception.speak(f"Here are the top {len(headlines)} {category} headlines, sir.")
        for i, h in enumerate(headlines, 1):
            self.perception.speak(f"Headline {i}: {h['title']}")

    def get_category_news(self, category, count=5):
        return self.get_headlines(count, category)
