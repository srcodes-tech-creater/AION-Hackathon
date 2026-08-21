# InstaIntel — Updated Hackathon MVP

## Run on Windows / VS Code
```powershell
cd C:\Users\school\Downloads\SR-InstaIntel-AI
.\venv\Scripts\Activate.ps1
cd .\ig-analyzer
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## What was upgraded
- Dashboard-style UI
- Followers/following/posts/likes/comments/views/activity/growth inputs
- Real engagement-rate calculation when required inputs exist
- Account health and activity indicators
- Explainable lead score
- AI business summary and recommendations
- Clear distinction between supplied data and calculated metrics
- JSON and CSV export
- Official Graph API remains an authorised-account integration path, not arbitrary scraping
