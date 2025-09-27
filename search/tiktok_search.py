#!/usr/bin/env python3
"""
TikTok Search using yt-dlp for URL processing
A reliable approach: Process TikTok URLs directly with yt-dlp
Note: Cannot search by hashtags, but can extract metadata from provided URLs
"""

import os
import re
from typing import List, Dict, Optional, Any
import yt_dlp


class TikTokSearcher:
    """TikTok video processor using yt-dlp for reliable metadata extraction"""

    def __init__(
        self,
        ms_token: Optional[str] = None,
        proxy: Optional[str] = None,
        per_hashtag: int = 10,
        max_results: int = 30,
        ydl_opts: Optional[dict] = None,
    ):
        """
        Initialize TikTok searcher

        Args:
            ms_token: Not used in this implementation (kept for API compatibility)
            proxy: Proxy server URL
            per_hashtag: Not used (kept for compatibility)
            max_results: Maximum total results to return
            ydl_opts: yt-dlp options override
        """
        # Keep ms_token for API compatibility, but we don't use it
        self.ms_token = ms_token
        self.proxy = proxy or os.getenv("HTTP_PROXY") or os.getenv("HTTPS_PROXY")
        self.per_hashtag = per_hashtag
        self.max_results = max_results
        self.ydl_opts = ydl_opts or {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": False,  # We need full metadata
            "socket_timeout": 15,
        }

    def search_videos(
        self,
        query: str,
        max_results: int = 10,
        max_duration: int = 180,
        min_duration: int = 5,
        narrative: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Process TikTok URLs or return instructions for manual search

        Args:
            query (str): Search query or TikTok URLs (separated by commas or newlines)
            max_results (int): Maximum number of results to return
            max_duration (int): Maximum video duration in seconds
            min_duration (int): Minimum video duration in seconds
            narrative (str, optional): Narrative to rank videos by relevance

        Returns:
            List[Dict]: List of video information dictionaries
        """
        try:
            # Check if query contains TikTok URLs
            urls = self._extract_tiktok_urls(query)

            if urls:
                # Process the provided URLs
                videos = []
                for url in urls[:max_results]:  # Limit to max_results
                    video_info = self._extract_with_ytdlp(url)
                    if video_info:
                        # Apply duration filtering
                        duration = video_info.get("duration", 0)
                        if min_duration <= duration <= max_duration:
                            videos.append(video_info)

                # If narrative is provided, rank videos by relevance
                if narrative and videos:
                    try:
                        from llm.rank_videos import VideoRanker

                        ranker = VideoRanker()
                        videos = ranker.rank_videos(videos, narrative)
                    except Exception as e:
                        print(
                            f"Warning: Could not rank videos by narrative relevance: {e}"
                        )

                return videos
            else:
                # No URLs found - provide helpful instructions
                print("TikTok Search Instructions:")
                print("1. Go to TikTok.com and search for:", query)
                print("2. Copy the URLs of videos you want to analyze")
                print(
                    "3. Use the /search-tiktok-videos endpoint with the URLs in the query field"
                )
                print("4. Separate multiple URLs with commas or new lines")
                print()
                print("Example URLs:")
                print("- https://www.tiktok.com/@username/video/1234567890")
                print("- https://vm.tiktok.com/abc123/")
                print()

                return []

        except Exception as e:
            print(f"Error processing TikTok content: {e}")
            return []

    def _extract_tiktok_urls(self, text: str) -> List[str]:
        """Extract TikTok URLs from text"""
        # TikTok URL patterns
        patterns = [
            r"https?://(?:www\.)?tiktok\.com/@[\w\.-]+/video/\d+",
            r"https?://vm\.tiktok\.com/[\w\d]+/?",
            r"https?://(?:www\.)?tiktok\.com/t/[\w\d]+/?",
        ]

        urls = []
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            urls.extend(matches)

        # Remove duplicates while preserving order
        seen = set()
        unique_urls = []
        for url in urls:
            if url not in seen:
                seen.add(url)
                unique_urls.append(url)

        return unique_urls

    def _extract_with_ytdlp(self, url: str) -> Optional[Dict[str, Any]]:
        """Use yt-dlp to get metadata from TikTok URL."""
        try:
            with yt_dlp.YoutubeDL(self.ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
        except Exception as e:
            print(f"Warning: Could not extract info for {url}: {e}")
            return None

        if not info:
            return None

        # Extract title from description or use a default
        title = info.get("title", "")
        if not title:
            description = info.get("description", "")
            title = description.split("\n")[0][:100] if description else "TikTok Video"

        return {
            "title": title,
            "url": url,  # Original TikTok URL
            "video_url": info.get("url", ""),  # Direct playable URL
            "id": info.get("id", ""),
            "uploader": info.get("uploader") or info.get("uploader_id", "Unknown"),
            "duration": int(info.get("duration") or 0),
            "view_count": int(info.get("view_count") or 0),
            "description": (
                info.get("description", "")[:200] + "..."
                if info.get("description")
                else ""
            ),
            # TikTok-specific metadata
            "likes_count": info.get("like_count", 0),
            "comment_count": info.get("comment_count", 0),
            "share_count": info.get("repost_count", 0),
            "timestamp": info.get("timestamp"),
        }

    def print_results(self, videos: List[Dict[str, Any]]) -> None:
        """
        Print search results in a formatted way

        Args:
            videos (List[Dict]): List of video information
        """
        if not videos:
            print("No TikTok videos processed.")
            print()
            print("To use TikTok search:")
            print("1. Go to TikTok.com manually")
            print("2. Search for your desired content")
            print("3. Copy the URLs of videos you want to analyze")
            print("4. Provide those URLs in the query field")
            return

        print(f"\n🎵 Processed {len(videos)} TikTok videos:\n")
        print("-" * 80)

        for i, video in enumerate(videos, 1):
            print(f"{i}. {video['title']}")
            print(f"   👤 Creator: @{video['uploader']}")
            print(f"   🔗 URL: {video['url']}")

            # Show relevance score if available
            if "relevance_score" in video:
                print(f"   📊 Relevance Score: {video['relevance_score']:.1f}/10")

            # Format duration
            duration = video["duration"]
            if duration:
                minutes = int(duration) // 60
                seconds = int(duration) % 60
                print(f"   ⏱️  Duration: {minutes}:{seconds:02d}")

            # Format view count
            views = video["view_count"]
            if views:
                if views >= 1000000:
                    print(f"   👁️  Views: {views/1000000:.1f}M")
                elif views >= 1000:
                    print(f"   👁️  Views: {views/1000:.1f}K")
                else:
                    print(f"   👁️  Views: {views}")

            # TikTok-specific metrics
            likes = video.get("likes_count", 0)
            if likes:
                if likes >= 1000000:
                    print(f"   ❤️  Likes: {likes/1000000:.1f}M")
                elif likes >= 1000:
                    print(f"   ❤️  Likes: {likes/1000:.1f}K")
                else:
                    print(f"   ❤️  Likes: {likes}")

            # Show description preview
            if video["description"]:
                print(f"   📝 Description: {video['description']}")

            # Show relevance reasoning if available
            if "relevance_reasoning" in video:
                print(f"   🔍 Relevance: {video['relevance_reasoning']}")

            print("-" * 80)
