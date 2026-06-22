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
    from PySide6 import QtWidgets, QtCore
except ImportError:
    # If missing, we can't update properly yet, so we'll just fail silently
    # or let the main app crash anyway if it's missing PySide6.
    pass

# Auto-Updater Configuration
CURRENT_VERSION = "1.0.1"
PROXY_ENDPOINT_URL = "https://halftone-updater-proxy.vercel.app/api/latest"

ROOT_DIR = Path(__file__).resolve().parent

# Prevent garbage collection of our workers (both check + download)
_check_worker = None
_updater_worker = None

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
            download_url = data.get("zipball_url")
            
            return {
                "version": tag_name.lstrip("vV"),
                "download_url": download_url,
                "use_auth": True 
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


class DownloadWorker(QtCore.QThread):
    finished_signal = QtCore.Signal(bool)
    
    def __init__(self, download_url: str, use_auth: bool):
        super().__init__()
        self.download_url = download_url
        self.use_auth = use_auth

    def run(self):
        """
        Downloads the zip file and extracts it over the current workspace in a background thread.
        """
        print(f"Updater: Downloading update from {self.download_url}")
        
        headers = {}
        if self.use_auth:
            pat = os.getenv("GITHUB_PAT")
            headers = {
                "Authorization": f"Bearer {pat}",
                "Accept": "application/vnd.github+json"
            }

        try:
            response = requests.get(self.download_url, headers=headers, stream=True, timeout=30)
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
            extracted_items = list(extract_dir.iterdir())
            if len(extracted_items) == 1 and extracted_items[0].is_dir():
                repo_root = extracted_items[0]
            else:
                repo_root = extract_dir
                
            # ISSUE 2 FIX: Target the specific subfolder that matches ROOT_DIR's name
            target_subfolder = repo_root / ROOT_DIR.name
            
            if target_subfolder.exists() and target_subfolder.is_dir():
                source_dir = target_subfolder
                print(f"Updater: Found target subfolder '{ROOT_DIR.name}' in the update archive.")
            else:
                print(f"Updater: Warning: target subfolder '{ROOT_DIR.name}' not found. Using repo root.")
                source_dir = repo_root
                
            # Overwrite files in ROOT_DIR
            print("Updater: Applying update...")
            for item in source_dir.iterdir():
                dest = ROOT_DIR / item.name
                if item.is_dir():
                    shutil.copytree(item, dest, dirs_exist_ok=True)
                else:
                    shutil.copy2(item, dest)
                    
            # Cleanup
            try:
                os.remove(zip_path)
                shutil.rmtree(extract_dir, ignore_errors=True)
            except Exception:
                pass 
                
            print("Updater: Update applied successfully.")
            self.finished_signal.emit(True)
            
        except Exception as e:
            print(f"Updater Error during download/extract: {e}")
            self.finished_signal.emit(False)


class UpdateCheckWorker(QtCore.QThread):
    """
    Runs _get_latest_release_info() on a background thread so the main
    thread is never blocked during startup.
    Emits update_available(version, download_url, use_auth) only when a
    newer release is actually found; emits no_update on any other outcome.
    """
    update_available = QtCore.Signal(str, str, bool)  # version, download_url, use_auth
    no_update = QtCore.Signal()

    def run(self):
        try:
            info = _get_latest_release_info()
            if not info:
                self.no_update.emit()
                return

            latest_version = info["version"]
            download_url = info["download_url"]

            if Version(latest_version) > Version(CURRENT_VERSION):
                self.update_available.emit(
                    latest_version,
                    download_url,
                    info.get("use_auth", False),
                )
            else:
                print(f"Updater: Already up-to-date (v{CURRENT_VERSION}).")
                self.no_update.emit()
        except Exception as e:
            print(f"Updater Error in background check: {e}")
            self.no_update.emit()


def check_for_updates(parent: QtWidgets.QWidget | None = None) -> None:
    """
    Non-blocking entry point for the updater.

    Starts a background QThread to query the release endpoint.  Returns
    immediately so the caller can proceed to win.show() / app.exec().
    If an update is found, the QMessageBox is raised from the main thread
    via Qt's normal signal/slot dispatch — which means the main window will
    already be visible on screen before any dialog appears.

    Parameters
    ----------
    parent:
        The main application window.  Passing it makes the dialogs appear
        centered over the window rather than at an arbitrary screen position.
    """
    global _check_worker, _updater_worker

    _check_worker = UpdateCheckWorker()

    def _on_update_found(latest_version: str, download_url: str, use_auth: bool) -> None:
        """Runs on the main thread once the background check completes."""
        global _updater_worker

        msg_box = QtWidgets.QMessageBox(parent)
        msg_box.setIcon(QtWidgets.QMessageBox.Icon.Information)
        msg_box.setWindowTitle("Update Available")
        msg_box.setText(
            f"A new version of Halftone is available!\n\n"
            f"Current Version: {CURRENT_VERSION}\n"
            f"New Version: {latest_version}\n\n"
            f"Would you like to update now?"
        )
        msg_box.setStandardButtons(
            QtWidgets.QMessageBox.StandardButton.Yes
            | QtWidgets.QMessageBox.StandardButton.No
        )
        msg_box.setDefaultButton(QtWidgets.QMessageBox.StandardButton.Yes)

        if msg_box.exec() != QtWidgets.QMessageBox.StandardButton.Yes:
            return

        # ISSUE 1 FIX: Setup background thread for downloading
        _updater_worker = DownloadWorker(download_url, use_auth)

        # Show an indeterminate progress dialog
        progress_dialog = QtWidgets.QProgressDialog(
            "Downloading and applying update...\nThis might take a moment.",
            None, 0, 0, parent,
        )
        progress_dialog.setWindowTitle("Updating Halftone")
        progress_dialog.setWindowModality(QtCore.Qt.WindowModality.ApplicationModal)
        progress_dialog.setCancelButton(None)  # Prevent cancellation during download

        def on_finished(success: bool):
            progress_dialog.accept()  # Close dialog and break the local event loop

            if success:
                success_box = QtWidgets.QMessageBox(parent)
                success_box.setIcon(QtWidgets.QMessageBox.Icon.Information)
                success_box.setWindowTitle("Update Complete")
                success_box.setText(
                    "The application has been successfully updated!\n\n"
                    "Please restart the application to apply the changes."
                )
                success_box.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Ok)
                success_box.exec()
                sys.exit(0)
            else:
                error_box = QtWidgets.QMessageBox(parent)
                error_box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
                error_box.setWindowTitle("Update Failed")
                error_box.setText(
                    "An error occurred while updating the application. "
                    "Check the console for details. Proceeding to launch the current version."
                )
                error_box.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Ok)
                error_box.exec()

        # Connect thread finish signal
        _updater_worker.finished_signal.connect(on_finished)

        # Start background thread
        _updater_worker.start()

        # Block the main execution thread here to wait for download to finish,
        # while keeping the UI event loop running to update the progress bar.
        progress_dialog.exec()

    _check_worker.update_available.connect(_on_update_found)
    _check_worker.start()
    # Returns immediately — the event loop will invoke _on_update_found
    # only if/when the worker finds a newer release.
