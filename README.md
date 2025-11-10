# QEEG Change Tracker & Interpreter

A Streamlit application for analyzing QEEG (Quantitative Electroencephalography) data changes between sessions, with AI-powered clinical interpretations.

## Features

- **CSV File Upload**: Upload and process multiple QEEG CSV files
- **Multiple Analysis Modes**:
  - Single Point Comparison
  - All Segments (for one Band)
  - All Bands (for one Segment)
- **Delta Calculations**: Signed or absolute delta calculations
- **Interactive Visualizations**: Plotly charts for data comparison
- **Statistical Flagging**: Automatically flags significant changes (>1.5 SD)
- **AI Interpretation**: Get clinical interpretations using Google's Gemini API with web search grounding

## Installation

1. Clone or download this repository

2. Create and activate a virtual environment (recommended):
```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
# On Linux/Mac:
source venv/bin/activate
# On Windows:
# venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Set up your Gemini API key (optional, for AI interpretations):
```bash
export GEMINI_API_KEY="your-api-key-here"
```

Or create a `.streamlit/secrets.toml` file:
```toml
GEMINI_API_KEY = "your-api-key-here"
```

## Running Locally

Make sure your virtual environment is activated, then:
```bash
streamlit run app.py
```

The app will open in your browser at `http://localhost:8501`

## Hosting Options

### Option 1: Streamlit Cloud (Recommended - Free)

Streamlit Cloud is the easiest way to host your app for free. Follow these steps:

#### Step 1: Push Your Code to GitHub

1. **Create a GitHub repository**:
   - Go to [github.com](https://github.com) and sign in
   - Click the "+" icon → "New repository"
   - Name it (e.g., `qeeg-tracker`)
   - Choose Public or Private
   - **Don't** initialize with README (we already have one)
   - Click "Create repository"

2. **Push your code to GitHub**:
   ```bash
   # Initialize git (if not already done)
   git init
   
   # Add all files
   git add .
   
   # Commit
   git commit -m "Initial commit: QEEG Change Tracker & Interpreter"
   
   # Add your GitHub repository as remote
   git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
   
   # Push to GitHub
   git branch -M main
   git push -u origin main
   ```

   **Note**: Replace `YOUR_USERNAME` and `YOUR_REPO_NAME` with your actual GitHub username and repository name.

#### Step 2: Deploy on Streamlit Cloud

1. **Go to Streamlit Cloud**:
   - Visit [share.streamlit.io](https://share.streamlit.io)
   - Click "Sign in" and authorize with your GitHub account

2. **Create a New App**:
   - Click the "New app" button
   - You'll see a form with these fields:
     - **Repository**: Select your GitHub repository from the dropdown
     - **Branch**: Select `main` (or `master` if that's your default branch)
     - **Main file path**: Enter `app.py`
     - **App URL**: This will be auto-generated (you can customize it)

3. **Configure Secrets (Optional - for API key)**:
   - Click "Advanced settings" to expand
   - Click "Secrets" tab
   - Add your Gemini API key:
     ```toml
     GEMINI_API_KEY = "your-api-key-here"
     ```
   - **Note**: Users can also enter the API key directly in the browser (the app supports both methods)

4. **Deploy**:
   - Click "Deploy" button
   - Wait for the deployment to complete (usually 1-2 minutes)
   - You'll see build logs in real-time

5. **Your app is live!**:
   - Your app will be available at: `https://YOUR_APP_NAME.streamlit.app`
   - You can share this URL with others
   - Any updates you push to GitHub will automatically redeploy

#### Step 3: Updating Your App

Whenever you make changes:
```bash
git add .
git commit -m "Your commit message"
git push
```

Streamlit Cloud will automatically detect the changes and redeploy your app (usually takes 1-2 minutes).

#### Troubleshooting

- **Build fails?** Check the build logs in Streamlit Cloud dashboard
- **App not loading?** Make sure `app.py` is in the root directory
- **API key not working?** Check that secrets are set correctly, or use the browser input field
- **Import errors?** Make sure all dependencies are in `requirements.txt`

### Option 2: Docker

1. **Create a Dockerfile**:
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

EXPOSE 8501

HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health

ENTRYPOINT ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

2. **Build and run**:
```bash
docker build -t qeeg-tracker .
docker run -p 8501:8501 -e GEMINI_API_KEY="your-key" qeeg-tracker
```

3. **Deploy to cloud platforms**:
   - **Heroku**: Use the Dockerfile with Heroku's container registry
   - **AWS ECS/Fargate**: Deploy the Docker container
   - **Google Cloud Run**: Deploy with Cloud Run
   - **Azure Container Instances**: Deploy the container

### Option 3: Traditional VPS/Server

1. **On your server**, install dependencies:
```bash
pip install -r requirements.txt
```

2. **Run with systemd** (create `/etc/systemd/system/qeeg-tracker.service`):
```ini
[Unit]
Description=QEEG Tracker Streamlit App
After=network.target

[Service]
Type=simple
User=your-user
WorkingDirectory=/path/to/app
Environment="GEMINI_API_KEY=your-key"
ExecStart=/usr/local/bin/streamlit run app.py --server.port=8501 --server.address=0.0.0.0
Restart=always

[Install]
WantedBy=multi-user.target
```

3. **Enable and start**:
```bash
sudo systemctl enable qeeg-tracker
sudo systemctl start qeeg-tracker
```

4. **Use nginx as reverse proxy** (optional):
```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://localhost:8501;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### Option 4: Railway

1. **Install Railway CLI**:
```bash
npm i -g @railway/cli
```

2. **Login and initialize**:
```bash
railway login
railway init
```

3. **Set environment variable**:
```bash
railway variables set GEMINI_API_KEY=your-key
```

4. **Deploy**:
```bash
railway up
```

### Option 5: Render

1. **Create a `render.yaml`**:
```yaml
services:
  - type: web
    name: qeeg-tracker
    env: python
    buildCommand: pip install -r requirements.txt
    startCommand: streamlit run app.py --server.port=$PORT --server.address=0.0.0.0
    envVars:
      - key: GEMINI_API_KEY
        sync: false
```

2. **Connect your GitHub repo** and deploy on [render.com](https://render.com)

## Getting a Gemini API Key

1. Go to [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Sign in with your Google account
3. Click "Create API Key"
4. Copy the key and add it to your environment variables or Streamlit secrets

## CSV Format

Your QEEG CSV files should have:
- **Row 1**: Band names (starting from column 2)
- **Column 1**: Segment names (starting from row 2)
- **Data cells**: Numeric values (z-scores or other metrics)

Example:
```csv
,Delta,Theta,Alpha,Beta
Fp1-Fp2,0.5,0.3,0.2,0.1
F3-F4,0.4,0.3,0.2,0.1
...
```

## Security Notes

- Never commit your API keys to version control
- Use environment variables or Streamlit secrets for sensitive data
- Consider adding authentication if deploying publicly

## License

This project is provided as-is for educational and research purposes.

