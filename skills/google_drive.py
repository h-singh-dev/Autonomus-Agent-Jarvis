import os
import io
import logging
import asyncio
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload
from config import get_config

logger = logging.getLogger('jarvis.google_drive')

SCOPES = ['https://www.googleapis.com/auth/drive']

class GoogleDrive:
    """
    Integrates with Google Drive API (v3) to search, download, upload, and list files.
    All calls are executed in worker threads via asyncio.to_thread to maintain async compatibility.
    """
    
    def __init__(self):
        config = get_config()
        self.creds_path = os.path.abspath(config.google_creds_path)
        # Store token.json in the auth directory (or base dir) next to credentials.json
        self.token_path = os.path.join(os.path.dirname(self.creds_path), "token.json")
        self.download_dir = os.path.abspath(config.download_path)

    def _authenticate(self):
        """Authenticates with Google API. Sync helper."""
        creds = None
        
        # Check if cached token exists
        if os.path.exists(self.token_path):
            try:
                creds = Credentials.from_authorized_user_file(self.token_path, SCOPES)
            except Exception as e:
                logger.error(f"Failed to load token file: {e}")

        # If credentials are not available or invalid, prompt user
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except Exception as e:
                    logger.error(f"Failed to refresh credentials: {e}")
                    creds = None
            
            if not creds:
                if not os.path.exists(self.creds_path):
                    raise FileNotFoundError(
                        f"Google OAuth credentials missing at: '{self.creds_path}'. "
                        f"Please place your Desktop OAuth client 'credentials.json' there."
                    )
                flow = InstalledAppFlow.from_client_secrets_file(self.creds_path, SCOPES)
                # First run will spin up local server to authorize in browser
                creds = flow.run_local_server(port=0)
            
            # Cache the token
            os.makedirs(os.path.dirname(self.token_path), exist_ok=True)
            with open(self.token_path, 'w') as token:
                token.write(creds.to_json())
                
        return build('drive', 'v3', credentials=creds)

    async def get_service(self):
        """Wraps authentication in an async thread-safe execution."""
        return await asyncio.to_thread(self._authenticate)

    async def search_file(self, name: str) -> list:
        """Searches Google Drive for files containing the specified name in their filename."""
        try:
            service = await self.get_service()
            
            def _sync_search():
                # Escape single quotes in name
                query_name = name.replace("'", "\\'")
                q_str = f"name contains '{query_name}' and trashed = false"
                logger.info(f"Searching Drive with query: {q_str}")
                
                results = service.files().list(
                    q=q_str,
                    spaces='drive',
                    fields='nextPageToken, files(id, name, mimeType, size)',
                    pageSize=20
                ).execute()
                return results.get('files', [])

            return await asyncio.to_thread(_sync_search)
        except Exception as e:
            logger.error(f"Drive search error: {e}")
            raise e

    async def download_file(self, file_id: str, filename: str) -> str:
        """Downloads a Google Drive file by ID into the local downloads directory."""
        try:
            service = await self.get_service()
            os.makedirs(self.download_dir, exist_ok=True)
            filepath = os.path.join(self.download_dir, filename)

            def _sync_download():
                request = service.files().get_media(fileId=file_id)
                fh = io.BytesIO()
                downloader = MediaIoBaseDownload(fh, request)
                done = False
                while not done:
                    status, done = downloader.next_chunk()
                    logger.info(f"Drive download {filename} progress: {int(status.progress() * 100)}%")
                
                with open(filepath, 'wb') as f:
                    f.write(fh.getvalue())
                return filepath

            return await asyncio.to_thread(_sync_download)
        except Exception as e:
            logger.error(f"Drive download failed for ID {file_id}: {e}")
            raise e

    async def download_by_name(self, name: str) -> str:
        """Searches for a file by name, and downloads the first exact or partial match."""
        files = await self.search_file(name)
        if not files:
            raise FileNotFoundError(f"No files matching '{name}' found on your Google Drive.")
        
        target = files[0]
        file_id = target['id']
        filename = target['name']
        
        logger.info(f"Found match: {filename} ({file_id}). Commencing download...")
        return await self.download_file(file_id, filename)

    async def upload_file(self, filepath: str) -> str:
        """
        Uploads a local file to Google Drive and modifies permission so anyone with the link can view.
        Returns the web shareable link.
        """
        try:
            if not os.path.exists(filepath):
                raise FileNotFoundError(f"Local file not found: {filepath}")

            service = await self.get_service()
            filename = os.path.basename(filepath)

            def _sync_upload():
                file_metadata = {'name': filename}
                # Simple binary mime type, Google Drive will auto-detect most standard formats
                media = MediaFileUpload(filepath, mimetype='application/octet-stream', resumable=True)
                
                logger.info(f"Uploading '{filename}' to Google Drive...")
                file = service.files().create(
                    body=file_metadata,
                    media_body=media,
                    fields='id, webViewLink'
                ).execute()
                
                file_id = file.get('id')
                webview_link = file.get('webViewLink')

                # Change permissions so the user can download it without auth issues
                permission = {
                    'type': 'anyone',
                    'role': 'reader'
                }
                service.permissions().create(
                    fileId=file_id,
                    body=permission
                ).execute()
                
                logger.info(f"File uploaded. Share Link: {webview_link}")
                return webview_link

            return await asyncio.to_thread(_sync_upload)
        except Exception as e:
            logger.error(f"Drive upload failed: {e}")
            raise e

    async def list_files(self, max_results: int = 20) -> str:
        """Lists the most recent files on Google Drive."""
        try:
            service = await self.get_service()

            def _sync_list():
                results = service.files().list(
                    pageSize=max_results,
                    fields="files(id, name, mimeType, size)",
                    q="trashed = false",
                    orderBy="modifiedTime desc"
                ).execute()
                files = results.get('files', [])
                
                if not files:
                    return "No files found on Google Drive."
                
                lines = [f"📂 **Recent files on Google Drive (last {len(files)}):**"]
                for f in files:
                    size = f.get('size')
                    if size:
                        size_mb = float(size) / (1024 * 1024)
                        size_str = f"({size_mb:.1f} MB)"
                    else:
                        size_str = "(folders/unknown)"
                    
                    lines.append(f"• {f['name']} {size_str}")
                return "\n".join(lines)

            return await asyncio.to_thread(_sync_list)
        except Exception as e:
            logger.error(f"Drive list files failed: {e}")
            return f"❌ Failed to list Google Drive files: {e}"
