import os.path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# If modifying these scopes, delete the file token.json.
SCOPES = ["https://www.googleapis.com/auth/drive"]

class DriveAuth:
    def __init__(self, credentials_path="credentials.json", token_path="token.json"):
        self.credentials_path = credentials_path
        self.token_path = token_path
        self.creds = None
        self.service = None

    def authenticate(self, interactive=False):
        """Authenticates the user and returns the Drive service.
        
        Args:
            interactive (bool): If True, will trigger local server flow (blocking).
                              If False, will raise Exception if creds are invalid/missing.
        """
        if os.path.exists(self.token_path):
            self.creds = Credentials.from_authorized_user_file(self.token_path, SCOPES)
        
        # If there are no (valid) credentials available...
        if not self.creds or not self.creds.valid:
            if self.creds and self.creds.expired and self.creds.refresh_token:
                try:
                    self.creds.refresh(Request())
                except Exception as e:
                    if not interactive:
                        raise Exception(f"Token expired and refresh failed: {e}")
                    # If refresh failed and we are interactive, fall through to re-login
                    self.creds = None
            
            # Check again as refresh might have succeeded
            if not self.creds or not self.creds.valid:
                if not interactive:
                    raise Exception("Authentication required. Please connect via /api/auth/connect")
                    
                if not os.path.exists(self.credentials_path):
                    raise FileNotFoundError(f"Credentials file not found at {self.credentials_path}. Please download it from GCP Console.")
                
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.credentials_path, SCOPES
                )
                self.creds = flow.run_local_server(port=0)
            
                # Save the credentials for the next run
                with open(self.token_path, "w") as token:
                    token.write(self.creds.to_json())

        self.service = build("drive", "v3", credentials=self.creds)
        return self.service

def get_service():
    """Helper to get authenticated service easily."""
    auth = DriveAuth()
    return auth.authenticate()
