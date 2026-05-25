import os
import sys
import json
import zipfile
import shutil
import tempfile
from pathlib import Path
from packaging.version import Version

try:
    import requests
    from dotenv import load_dotenv
    from PySide6 import QtWidgets
except ImportError:
    # If missing, we can't update properly yet, so we'll just fail silently
    # or let the main app crash anyway if it's missing PySide6.
    pass

# Auto-Updater Configuration
CURRENT_VERSION = "1.0.0"
PROXY_ENDPOINT_URL = "https://halftone-updater-proxy.vercel.app/api/latest"

ROOT_DIR = Path(__file__).resolve().parent

def _get_latest_release_info() -> dict | None:
    """
    Fetches the latest release info.
    Local Dev Mode: If GITHUB_PAT and GITHUB_REPO are found in .env, it queries GitHub API directly.
    Production Mode: Pings the secure Vercel proxy.
    Returns a dict with 'version' and 'download_url' or None if failed.
    """
    # Attempt to load local .env file (ignoring if missing)
    load_dotenv(ROOT_DIR / ".env")

    pat = os.getenv("GITHUB_PAT")
    repo = os.getenv("GITHUB_REPO")

    try:
        if pat and repo:
            # --- LOCAL DEV MODE ---
            # Query GitHub API securely using local PAT
            print("Updater: Running in Local Dev Mode (using .env GITHUB_PAT)")
            url = f"https://api.github.com/repos/{repo}/releases/latest"
            headers = {
                "Authorization": f"Bearer {pat}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28"
            }
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            tag_name = data.get("tag_name", "0.0.0")
            # Usually release assets hold the zip, but we can use zipball_url
            # Wait, zipball_url needs PAT to download if it's a private repo.
            # We will pass the zipball_url, and the download function will use the PAT.
            download_url = data.get("zipball_url")
            
            return {
                "version": tag_name.lstrip("vV"),
                "download_url": download_url,
                "use_auth": True # Indicates we need to use the PAT to download
            }
        else:
            # --- PRODUCTION MODE ---
            # Query the secure Serverless Proxy
            print("Updater: Running in Production Mode (querying Proxy)")
            response = requests.get(PROXY_ENDPOINT_URL, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            return {
                "version": str(data.get("latest_version", "0.0.0")).lstrip("vV"),
                "download_url": data.get("download_url"),
                "use_auth": False
            }
    except Exception as e:
        print(f"Updater Error checking for updates: {e}")
        return None

def _download_and_extract(download_url: str, use_auth: bool):
    """
    Downloads the zip file and extracts it over the current workspace.
    """
    print(f"Updater: Downloading update from {download_url}")
    
    headers = {}
    if use_auth:
        pat = os.getenv("GITHUB_PAT")
        headers = {
            "Authorization": f"Bearer {pat}",
            "Accept": "application/vnd.github+json"
        }

    try:
        response = requests.get(download_url, headers=headers, stream=True, timeout=30)
        response.raise_for_status()
        
        # Save to temporary zip file
        fd, zip_path = tempfile.mkstemp(suffix=".zip", prefix="halftone_update_")
        os.close(fd)
        
        with open(zip_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
                
        # Extract the zip
        print("Updater: Extracting update...")
        extract_dir = Path(tempfile.mkdtemp(prefix="halftone_extracted_"))
        
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)
            
        # GitHub zipballs usually contain a single root folder (e.g. repo-name-commitish/)
        # We need to find that root folder to move its contents out.
        extracted_items = list(extract_dir.iterdir())
        if len(extracted_items) == 1 and extracted_items[0].is_dir():
            source_dir = extracted_items[0]
        else:
            source_dir = extract_dir
            
        # Overwrite files in ROOT_DIR
        print("Updater: Applying update...")
        for item in source_dir.iterdir():
            dest = ROOT_DIR / item.name
            if item.is_dir():
                # We can use shutil.copytree with dirs_exist_ok=True in Python 3.8+
                shutil.copytree(item, dest, dirs_exist_ok=True)
            else:
                shutil.copy2(item, dest)
                
        # Cleanup
        try:
            os.remove(zip_path)
            shutil.rmtree(extract_dir, ignore_errors=True)
        except Exception:
            pass # Non-critical cleanup
            
        print("Updater: Update applied successfully.")
        return True
    except Exception as e:
        print(f"Updater Error during download/extract: {e}")
        return False

def check_for_updates():
    """
    Main entry point for the updater.
    Must be called after QApplication is created, but before the main window is shown,
    so we can show QMessageBoxes.
    """
    info = _get_latest_release_info()
    if not info:
        return
        
    latest_version = info["version"]
    download_url = info["download_url"]
    
    try:
        if Version(latest_version) > Version(CURRENT_VERSION):
            # Prompt User
            msg_box = QtWidgets.QMessageBox()
            msg_box.setIcon(QtWidgets.QMessageBox.Icon.Information)
            msg_box.setWindowTitle("Update Available")
            msg_box.setText(f"A new version of Halftone is available!\n\nCurrent Version: {CURRENT_VERSION}\nNew Version: {latest_version}\n\nWould you like to update now?")
            msg_box.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No)
            msg_box.setDefaultButton(QtWidgets.QMessageBox.StandardButton.Yes)
            
            if msg_box.exec() == QtWidgets.QMessageBox.StandardButton.Yes:
                # Show a waiting dialog
                progress_box = QtWidgets.QMessageBox()
                progress_box.setIcon(QtWidgets.QMessageBox.Icon.Information)
                progress_box.setWindowTitle("Updating")
                progress_box.setText("Downloading and applying update. Please wait...\nThis might take a moment.")
                progress_box.setStandardButtons(QtWidgets.QMessageBox.StandardButton.NoButton)
                progress_box.show()
                
                # Force UI update so the dialog shows up before the blocking download
                QtWidgets.QApplication.processEvents()
                
                success = _download_and_extract(download_url, info.get("use_auth", False))
                
                progress_box.close()
                
                if success:
                    success_box = QtWidgets.QMessageBox()
                    success_box.setIcon(QtWidgets.QMessageBox.Icon.Information)
                    success_box.setWindowTitle("Update Complete")
                    success_box.setText("The application has been successfully updated!\n\nPlease restart the application to apply the changes.")
                    success_box.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Ok)
                    success_box.exec()
                    sys.exit(0)
                else:
                    error_box = QtWidgets.QMessageBox()
                    error_box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
                    error_box.setWindowTitle("Update Failed")
                    error_box.setText("An error occurred while updating the application. Check the console for details. Proceeding to launch the current version.")
                    error_box.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Ok)
                    error_box.exec()
                    
    except Exception as e:
        print(f"Updater Error comparing versions or showing UI: {e}")
