"""
Video Search Query Generator

This module uses the LLM client to generate optimized YouTube search queries
based on a given story. It provides functionality to analyze stories and
generate a single, effective search string for finding suitable video content.
"""

import logging
from typing import Dict, Any, Optional
from clients.openai_client import OpenAIClient

# Set up logging
logger = logging.getLogger(__name__)

# Default max retries for keyword validation
DEFAULT_MAX_VALIDATION_RETRIES = 3


class VideoKeywordGenerator:
    """Generate YouTube search query based on story content using LLM."""

    def __init__(self, openai_client: Optional[OpenAIClient] = None):
        """
        Initialize the video search query generator.

        Args:
            openai_client: Optional OpenAI client instance. If None, creates a new one.
        """
        self.openai_client = openai_client or OpenAIClient()

    def generate_keywords(
        self,
        narrative: str,
        story: str,
        max_keywords: int = 10,
        validate_against_narrative: bool = True,
        max_validation_retries: int = DEFAULT_MAX_VALIDATION_RETRIES,
    ) -> Dict[str, Any]:
        """
        Generate a single optimized YouTube search query based on a story.
        
        Keywords are generated from the STORY ONLY, then validated against
        the narrative to ensure alignment. If validation fails, retries with
        a new generation.

        Args:
            narrative: The narrative content (used for validation only)
            story: The story content to generate keywords from
            max_keywords: Not used, kept for API compatibility
            validate_against_narrative: Whether to validate keywords against narrative
            max_validation_retries: Maximum number of retry attempts if validation fails

        Returns:
            Dictionary containing:
            - search_query: Single optimized YouTube search string
            - validation_passed: Whether the keywords passed narrative validation
            - validation_attempts: Number of attempts made

        Raises:
            Exception: If search query generation fails after all retries
        """
        attempts = 0
        last_search_query = None
        previous_queries = []
        
        while attempts < max_validation_retries:
            attempts += 1
            
            try:
                # Create system prompt for search query generation (story-only)
                system_prompt = self._create_system_prompt()

                # Create user prompt with STORY ONLY (not narrative)
                user_prompt = self._create_user_prompt_story_only(story, previous_queries)

                # Generate search query using LLM
                response = self.openai_client.generate_simple_completion(
                    prompt=user_prompt,
                    system_prompt=system_prompt,
                    temperature=0.8 + (attempts * 0.05),  # Slightly increase creativity on retries
                    max_tokens=50,
                )

                # Clean up the response
                search_query = response.strip().strip('"').strip("'")
                last_search_query = search_query
                
                logger.info(f"Generated search query (attempt {attempts}): {search_query}")

                # Validate against narrative if enabled
                if validate_against_narrative and narrative:
                    is_valid, reasoning = self._validate_keywords_against_narrative(
                        search_query, narrative
                    )
                    
                    if is_valid:
                        logger.info(f"Keywords validated successfully: {search_query}")
                        return {
                            "search_query": search_query,
                            "validation_passed": True,
                            "validation_attempts": attempts,
                            "validation_reasoning": reasoning,
                        }
                    else:
                        logger.warning(
                            f"Keywords failed validation (attempt {attempts}): {reasoning}"
                        )
                        previous_queries.append(search_query)
                        continue
                else:
                    # No validation required
                    return {
                        "search_query": search_query,
                        "validation_passed": None,  # Not validated
                        "validation_attempts": attempts,
                    }

            except Exception as e:
                logger.error(f"Search query generation failed (attempt {attempts}): {str(e)}")
                if attempts >= max_validation_retries:
                    raise Exception(f"Failed to generate search query after {attempts} attempts: {str(e)}")

        # If we exhausted retries, return the last query with validation_passed=False
        logger.warning(f"Exhausted {max_validation_retries} retries, returning last query: {last_search_query}")
        return {
            "search_query": last_search_query,
            "validation_passed": False,
            "validation_attempts": attempts,
            "validation_reasoning": "Exhausted retry attempts",
        }

    def _validate_keywords_against_narrative(
        self, search_query: str, narrative: str
    ) -> tuple[bool, str]:
        """
        Validate that generated keywords represent the narrative theme.
        
        Args:
            search_query: The generated search query to validate
            narrative: The narrative to validate against
            
        Returns:
            Tuple of (is_valid: bool, reasoning: str)
        """
        try:
            system_prompt = """You are a content alignment validator. Your task is to determine if a YouTube search query adequately represents a given narrative theme.

Evaluate whether the search query:
1. Captures the core concept of the narrative
2. Would find videos that align with the narrative's message
3. Is specific enough to be useful but not so narrow it misses the point

Respond with ONLY a JSON object in this exact format:
{"valid": true, "reasoning": "Brief explanation"}
or
{"valid": false, "reasoning": "Brief explanation of why it doesn't represent the narrative"}

Be reasonably lenient - the query doesn't need to be perfect, just representative of the narrative theme."""

            user_prompt = f"""Narrative: "{narrative}"

Search Query: "{search_query}"

Does this search query adequately represent the narrative theme? Respond with JSON only."""

            response = self.openai_client.generate_simple_completion(
                prompt=user_prompt,
                system_prompt=system_prompt,
                temperature=0.3,  # Low temperature for consistent validation
                max_tokens=150,
            )

            # Parse the response
            import json
            cleaned_response = response.strip()
            if cleaned_response.startswith("```json"):
                cleaned_response = cleaned_response[7:]
            if cleaned_response.startswith("```"):
                cleaned_response = cleaned_response[3:]
            if cleaned_response.endswith("```"):
                cleaned_response = cleaned_response[:-3]
            cleaned_response = cleaned_response.strip()
            
            result = json.loads(cleaned_response)
            return result.get("valid", False), result.get("reasoning", "No reasoning provided")

        except Exception as e:
            logger.error(f"Keyword validation failed: {str(e)}")
            # On validation error, assume valid to not block the flow
            return True, f"Validation error (assumed valid): {str(e)}"

    def _create_system_prompt(self) -> str:
        """Create the system prompt for search query generation."""

        return """You are a YouTube search expert. Your task is to generate ONE optimized search query based on a story.

Instructions:
- Your goal is to create a search query (2-6 words) that helps find relevant YouTube videos based on the story content.
- Focus on the concrete elements, actions, and scenarios described in the story.
- Favor phrases that reflect change, action, or emotional stakes (e.g., quitting, overcoming, learning, rediscovering), rather than static descriptors.
- Avoid generic terms. Use specific, searchable phrases that reflect the unique aspects of the story.
- Do not include quotes, formatting, or additional commentary.

Examples:

Story: A burnt-out office worker rediscovers their love for music and begins performing at open mics.  
→ "office worker musician transition"

Story: An elderly librarian learns to use tablets to help visitors access digital resources.
→ "elderly librarian uses tablets"

Story: A teenager teaches their grandmother how to play video games, creating unexpected friendship.
→ "grandma grandson gaming"

Story: A college student starts a mindfulness club after overcoming anxiety through meditation.
→ "student anxiety meditation"

Story: A shy accountant discovers street art and transforms their neighborhood with colorful murals.
→ "accountant street art transformation"

Story: A person afraid of heights decides to go skydiving and discovers inner strength.
→ "fear of heights skydiving"

Story: A factory worker secretly paints abstract self-portraits at night, eventually displaying them anonymously around town.  
→ "factory worker secret street art"

Story: Neighbors organize to save a local park from being turned into a parking lot.
→ "neighbors save local park"

Story: Someone with social anxiety starts a podcast and builds confidence through storytelling.
→ "social anxiety podcast confidence"

Return ONLY the search query. Nothing else."""

    def _create_user_prompt_story_only(self, story: str, previous_queries: list = None) -> str:
        """Create the user prompt with the story content only (no narrative)."""
        
        prompt = f"""Story: "{story}"

Based on the story, generate ONE YouTube search query that would surface videos reflecting the core scenario or theme."""

        if previous_queries:
            prompt += f"""

NOTE: The following queries were already tried and rejected. Generate a DIFFERENT query:
{', '.join(f'"{q}"' for q in previous_queries)}"""

        return prompt

    def _create_user_prompt(self, story: str, narrative: str) -> str:
        """Create the user prompt with the story content.
        
        DEPRECATED: Use _create_user_prompt_story_only instead.
        Kept for backward compatibility.
        """
        return self._create_user_prompt_story_only(story)
