# Business Research Assistant

A comprehensive, independent Chrome Extension for business research and data extraction.

## Features
- **Data Extraction**: Research businesses via Google Maps and website crawling.
- **Background Jobs**: Asynchronous processing with progress monitoring.
- **Duplicate Detection**: Smart detection for high-quality datasets.
- **Export System**: Export results to CSV, Excel, or JSON.
- **Dashboard**: Professional side panel for monitoring and management.

## Installation

### Backend Setup
1. Ensure Python 3.10+ is installed.
2. Run `run.bat` to set up the virtual environment and install dependencies.
3. Configure your `.env` file based on `.env.example` (add Google Maps API keys).
4. Start the server:
   ```bash
   call venv\Scripts\activate
   uvicorn backend.main:app --reload
   ```

### Chrome Extension Setup
1. Open Chrome and go to `chrome://extensions/`.
2. Enable "Developer mode" in the top right corner.
3. Click "Load unpacked" and select the `extension/` directory.

## Configuration
- Update API URLs and research settings in the Extension Options page.
- Ensure the backend is running at `http://127.0.0.1:8000` for communication.

## License
Proprietary.
