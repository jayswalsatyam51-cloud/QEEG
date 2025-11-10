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

1. **Push to GitHub**:
   - Create a new repository on GitHub
   - Push your code:
   ```bash
   git init
   git add .
   git commit -m "Initial commit"
   git remote add origin https://github.com/yourusername/qeeg-tracker.git
   git push -u origin main
   ```

2. **Deploy on Streamlit Cloud**:
   - Go to [share.streamlit.io](https://share.streamlit.io)
   - Sign in with your GitHub account
   - Click "New app"
   - Select your repository and branch
   - Set the main file path to `app.py`
   - Add your `GEMINI_API_KEY` in the "Secrets" section:
     ```
     GEMINI_API_KEY = "your-api-key-here"
     ```
   - Click "Deploy"

3. **Your app will be live** at `https://your-app-name.streamlit.app`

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

