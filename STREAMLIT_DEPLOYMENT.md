# Streamlit Deployment Guide

## Deployment on Streamlit Cloud

Follow these steps to deploy your app to Streamlit Cloud:

### Step 1: Push Code to GitHub ✅
Your code is already pushed to: `https://github.com/thomas-oparinde/Lath_smart_framework`

### Step 2: Deploy to Streamlit Cloud
1. Go to **https://share.streamlit.io**
2. Click **"New app"**
3. Connect your GitHub repository:
   - **Repository:** thomas-oparinde/Lath_smart_framework
   - **Branch:** agents/github-deployment-streamlit (or main after merge)
   - **Main file path:** streamlit_app.py
4. Click **"Deploy"**

### Step 3: Configure Secrets (if needed)
1. In Streamlit Cloud dashboard, go to your app's settings
2. Click **"Secrets"**
3. Add your environment variables in TOML format
4. Example:
   ```toml
   DATABASE_URL = "your_database_url"
   API_KEY = "your_api_key"
   ```

### Local Testing Before Deployment
Test your app locally with:
```bash
streamlit run streamlit_app.py
```

### Troubleshooting
- If dependencies fail, check `requirements.txt`
- Ensure all imports in `streamlit_app.py` are available
- Check app logs in Streamlit Cloud dashboard

## Files Structure
- `streamlit_app.py` - Main entry point
- `requirements.txt` - Python dependencies
- `.streamlit/config.toml` - Streamlit configuration
- `.streamlit/secrets_template.toml` - Template for secrets

## Key Dependencies
- streamlit
- pandas
- numpy
- cryptography
- gradio
