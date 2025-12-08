# Copilot Instructions for IssarVideos

## Architecture Overview

This is a **FastAPI-based video narratives platform** that manages story generation and tagging workflows using **Google Sheets as the primary database**. The core concept: users tag narrative-story pairs for quality, while AI generates optimized YouTube search queries and video content.

### Key Components

- **FastAPI backend** (`main.py`) - Single monolithic API server with 25+ endpoints
- **Google Sheets integration** (`db/sheets_narratives_db.py`) - Primary data layer, no traditional DB
- **AI story generation** (`llm/get_story.py`) - OpenAI GPT-4 integration for narrative-to-story conversion
- **YouTube search optimization** (`llm/get_videos.py`, `search/youtube_search.py`) - AI-powered search query generation + yt-dlp video search
- **Collaborative tagging UI** (`static/tagger.html`) - Main user interface for quality assessment
- **Analytics dashboard** (`static/report.html`) - Progress tracking and user leaderboards

## Essential Development Patterns

### Google Sheets as Database

```python
# All data operations go through SheetsNarrativesDB
db = SheetsNarrativesDB(credentials_path, sheet_id)
db.load_all_sheets_data()  # Loads ALL sheets into single DataFrame
record = db.get_random_not_fully_tagged_row()  # Core tagging workflow
```

**Critical**: Always use `load_all_sheets_data()` for cross-sheet operations. Individual sheet loading is for specific workflows only.

### Pydantic Model Patterns

```python
# All API models in data/video_record.py follow this pattern:
class VideoRecord(BaseModel):
    Sheet: str  # Topic/category
    Narrative: str  # Source narrative
    Story: Optional[str] = None  # AI-generated story
    Tagger_1: Optional[str] = None  # Username
    Tagger_1_Result: Optional[int] = None  # 1=Yes, 2=No, 3=TooObvious, 4=Problem
```

### AI Integration Pattern

```python
# Story generation follows this workflow:
generator = StoryGenerator()
result = generator.get_story(narrative="...", style="dramatic")
# Returns: {"story": "...", "word_count": 42}

# Then generate YouTube search query:
video_gen = VideoKeywordGenerator()
search_result = video_gen.generate_keywords(story=result["story"])
# Returns: {"search_query": "family secrets mystery"}
```

## Development Workflows

### Running Tests

```bash
# Comprehensive test suite (preferred)
python tests/run_all_tests.py

# Category-specific testing
python tests/run_all_tests.py --type integration
python tests/run_all_tests.py --type unit
python tests/run_all_tests.py --type ui
```

### Local Development Setup

```bash
poetry install
poetry shell
export GOOGLE_SHEETS_CREDENTIALS_PATH="/path/to/credentials.json"
export GOOGLE_SHEETS_ID="your_sheet_id"
echo "OPENAI_API_KEY=sk-..." > .env
uvicorn main:app --reload --port 8000
```

### Cloud Deployment

```bash
# Uses Cloud Build + Cloud Run
./deploy.sh your-project-id us-central1
# See cloudbuild.yaml for complete CI/CD pipeline
```

## Project-Specific Conventions

### URL Handling

- **Always** convert YouTube Shorts URLs to regular format using `convert_youtube_shorts_url()`
- Use URL decoding for path parameters: `urllib.parse.unquote(link)`

### Error Handling Pattern

```python
try:
    # Database/AI operations
    result = db.some_operation()
except Exception as e:
    logger.error(f"Operation failed: {str(e)}")
    raise HTTPException(status_code=500, detail=f"Failed: {str(e)}")
```

### Environment-Based Configuration

```python
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
# Production = Cloud Run, Development = local with Google Sheets warnings
```

## Integration Points

### Google Sheets Client (`clients/sheets_client.py`)

- Wraps Google Sheets API with pandas DataFrame operations
- Handles batch reads to minimize API calls (N+1 → 2 calls)
- Uses service account authentication or default credentials on Cloud Run

### OpenAI Integration (`clients/openai_client.py`)

- Wrapper around OpenAI API with connection validation
- Test endpoint: `GET /test-openai-connection`
- All prompts are in respective LLM modules, not centralized

### YouTube Search (`search/youtube_search.py`)

- Uses yt-dlp for video metadata extraction
- Duration filtering (45s min, 300s max typical)
- Narrative-based video ranking when provided

## Key Files for New Features

- **API endpoints**: Add to `main.py` (follows single-file monolith pattern)
- **Data models**: Extend `data/video_record.py` (Pydantic models)
- **AI features**: New modules in `llm/` directory
- **Database operations**: Extend `db/sheets_narratives_db.py`
- **Frontend**: Static files in `static/` (vanilla HTML/CSS/JS)
- **Tests**: Follow 3-tier structure: `tests/{unittest,integration,ui}/`

## Testing Philosophy

- **Unit tests**: Component logic (story generation, data models)
- **Integration tests**: API endpoints with Google Sheets backend
- **UI tests**: HTML structure and JavaScript functionality
- Use `tests/run_all_tests.py` for unified execution with detailed reporting
- Mock external APIs (OpenAI) in tests, but use real Google Sheets in isolated test sheets

## Common Debugging

- **Google Sheets errors**: Check `GOOGLE_SHEETS_CREDENTIALS_PATH` and sheet permissions
- **OpenAI timeouts**: Test with `/test-openai-connection` endpoint
- **Data refresh issues**: Use `/refresh-data` endpoint after manual sheet edits
- **YouTube search failures**: yt-dlp dependency issues or region restrictions
