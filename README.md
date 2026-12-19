# AI-Powered Resume Analyzer

Upload a PDF resume, extract skills with Google Gemini, match it with a job description,
and get personalised improvement suggestions.

## Setup (Windows, VS Code)
1. `python -m venv venv`
2. `venv\Scripts\activate`
3. `pip install -r requirements.txt`
4. Open `.env` and replace `paste_your_key_here` with your key from https://aistudio.google.com/apikey
5. `streamlit run app.py`

## Folder structure
- `app.py` - Streamlit UI and navigation
- `modules/resume_parser.py` - PDF text extraction
- `modules/skill_extractor.py` - Gemini skill / education / project extraction
- `modules/job_matcher.py` - job matching and explainable score
- `modules/recommender.py` - AI recommendations
- `modules/gemini_client.py` - shared Gemini connection and error handling

Optional: set `GEMINI_MODEL` in `.env` to change the model (default `gemini-2.5-flash`).
