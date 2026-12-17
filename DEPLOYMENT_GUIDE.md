# Deployment Guide

## GitHub
1. Create a new repository on GitHub.
2. Upload app.py, requirements.txt, README.md, APPROACH.md and DEPLOYMENT_GUIDE.md.
3. Do not upload `.venv` or `roster.db`.

## Streamlit Community Cloud
1. Sign in to Streamlit Community Cloud using GitHub.
2. Select New app.
3. Choose your repository and select `app.py`.
4. Click Deploy.
5. Open the public URL and test the app.

Note: This version uses a local SQLite database. Hosted services may reset local files after a restart or redeployment. For a permanent production database, use a managed database service.
