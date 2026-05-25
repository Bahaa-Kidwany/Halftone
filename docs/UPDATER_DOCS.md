# Nesting Hyper Halftone - Auto-Updater Documentation

This document explains the architecture and usage of the Auto-Updater feature, ensuring the private GitHub repository remains fully secure while allowing seamless client updates.

## Architecture Overview

Because the GitHub repository is **Private**, we cannot distribute the GitHub Personal Access Token (PAT) directly in the source code or inside the compiled executable. If we did, the client could extract it and gain read (or write) access to your repository.

To solve this, we use a **Serverless Proxy Architecture** for Production, and a **Direct API fallback** for Local Development.

### 1. Production Mode (Secure Proxy)

In Production, the `updater.py` script pings a public endpoint hosted on a serverless platform (e.g., Vercel, Render, or AWS Lambda).

**Flow:**
1. App launches and sends a GET request to `https://halftone-updater-proxy.vercel.app/api/latest`.
2. The Vercel function (which securely holds the `GITHUB_PAT` as a server environment variable) queries the GitHub API: `GET /repos/OWNER/REPO/releases/latest`.
3. The Vercel function responds to the client with a JSON payload:
   ```json
   {
       "latest_version": "1.0.1",
       "download_url": "https://api.github.com/repos/OWNER/REPO/zipball/v1.0.1"
   }
   ```
   *Note: If the repository is private, the download URL requires authentication. Therefore, the Vercel proxy should ideally download the zip and pipe it back to the client, OR the Vercel proxy generates a short-lived temporary download URL. For simplicity in the proxy implementation, if the proxy just pipes the download, the `download_url` returned to the app would be another endpoint on your proxy, e.g., `https://halftone-updater-proxy.vercel.app/api/download?version=1.0.1`.*

### 2. Local Development Mode (Direct API)

For local development and testing, you can bypass the proxy entirely by using a `.env` file.

**Flow:**
1. The app checks if a `.env` file exists in the root directory (where `main.py` is located).
2. If it finds `GITHUB_PAT` and `GITHUB_REPO` inside `.env`, it will query the GitHub API directly.
3. This allows you to test the updater logic (downloading, extracting, UI prompts) without needing to deploy or update the Vercel proxy every time.

---

## How to Test Locally on Windows Right Now

Follow these steps to simulate an update process on your local machine.

### Step 1: Create a `.env` File
In the same directory as `main.py` (i.e., `d:\pr\Halftone\13 16-2-2026`), create a file named `.env` and add the following contents:

```env
GITHUB_PAT=github_pat_11YOUR_TOKEN_HERE
GITHUB_REPO=YourUsername/Halftone
```

> **Security Note:** `.env` has been added to `.gitignore`. Never commit this file.

### Step 2: Create a Test Release on GitHub
1. Go to your private GitHub repository for Halftone.
2. Click on **Releases** -> **Draft a new release**.
3. Choose a tag name that is higher than `"1.0.0"` (e.g., `"v1.0.1"`).
4. Publish the release. (GitHub automatically creates a source code `.zip` for the release).

### Step 3: Run the Application
Run the application locally using your virtual environment:

```powershell
d:\pr\Halftone\.venv\Scripts\python.exe main.py
```

### Step 4: Verify the Update Flow
1. Before the main UI appears, you should see a prompt: `"A new version of Halftone is available! ... Would you like to update now?"`
2. Click **Yes**.
3. The app will download the `.zip` securely using your PAT from `.env`.
4. It will extract and overwrite the local files.
5. You will see a success message asking you to restart the app.

---

## Setting up the Vercel Proxy (Production)

When you are ready to distribute the app, you need to set up the Proxy.

1. Create a new directory for your proxy project.
2. Inside, create an `api/latest.js` file for Vercel Serverless Functions.
3. Example implementation (Node.js):

```javascript
// api/latest.js
export default async function handler(req, res) {
  const PAT = process.env.GITHUB_PAT;
  const REPO = process.env.GITHUB_REPO; // e.g., "Bahaa-Kidwany/Halftone"

  try {
    const response = await fetch(`https://api.github.com/repos/${REPO}/releases/latest`, {
      headers: {
        'Authorization': `Bearer ${PAT}`,
        'Accept': 'application/vnd.github+json'
      }
    });
    
    if (!response.ok) throw new Error("Failed to fetch from GitHub");
    
    const data = await response.json();
    
    res.status(200).json({
      latest_version: data.tag_name,
      // For a private repo, you'd route the download through another API route
      // e.g., download_url: `https://${req.headers.host}/api/download?tag=${data.tag_name}`
      download_url: `https://${req.headers.host}/api/download?tag=${data.tag_name}`
    });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
}
```

```javascript
// api/download.js
export default async function handler(req, res) {
  const PAT = process.env.GITHUB_PAT;
  const REPO = process.env.GITHUB_REPO;
  
  // Note: For large zips, streaming is preferred over buffering.
  // This is a basic example.
  const response = await fetch(`https://api.github.com/repos/${REPO}/zipball/${req.query.tag}`, {
      headers: {
        'Authorization': `Bearer ${PAT}`,
        'Accept': 'application/vnd.github+json'
      }
  });
  
  response.body.pipe(res);
}
```

4. Deploy to Vercel and set `GITHUB_PAT` and `GITHUB_REPO` in the Vercel Project Environment Variables.
5. Make sure `PROXY_ENDPOINT_URL` in `updater.py` matches your deployed Vercel URL.
