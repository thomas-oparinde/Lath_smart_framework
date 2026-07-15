# LAUTECH Collab Space

This repository contains a university collaboration system with Streamlit UI, secure messaging, lecture hall booking, and file sharing.

## Recommended Streamlit Deployment

### 1. App entry point
Use `streamlit_app.py` as the launch file:

```bash
streamlit run streamlit_app.py
```

`streamlit_app.py` imports and starts the Streamlit application in `Lath_smart_framework.py`.

### 2. Dependencies
Install dependencies using:

```bash
pip install -r requirements.txt
```

`requirements.txt` includes:
- `streamlit`
- `pandas`
- `numpy`
- `cryptography`
- `gradio`

### 3. Streamlit Cloud Deployment
1. Push the repository to GitHub.
2. Go to https://share.streamlit.io
3. Connect your GitHub account.
4. Choose this repository.
5. Set the app file to `streamlit_app.py`.

### 4. Local database and uploads
The app uses:
- `lautech_collab.db`
- `uploads/`
- `secret.key`

These are stored locally and may not persist across Streamlit Cloud restarts. For production, consider using an external database and storage.

### 5. Notes
- `Lath_smart_framework.py` is the Streamlit application.
- `app.py` is a separate Gradio app and is not required for Streamlit deployment.
- `.gitignore` already excludes database files, the secret key, uploads, and local environment artifacts.
