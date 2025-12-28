from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .auth import DriveAuth
from .services import DriveOptimizer
from .cache import FileMetadataCache, CacheSyncManager
from fastapi.responses import JSONResponse
import os
import logging

# Configure logging
log_file = os.environ.get('LOG_FILE', None)
handlers = []

if log_file:
    # Log to file
    file_handler = logging.FileHandler(log_file)
    file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
    handlers.append(file_handler)
else:
    # Log to console
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
    handlers.append(console_handler)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=handlers
)
logger = logging.getLogger(__name__)

if log_file:
    logger.info(f"Logging to file: {log_file}")
else:
    logger.info("Logging to console")

app = FastAPI()

# Allow frontend to communicate with backend
origins = [
    "http://localhost:5173",  # Vite default port
    "http://localhost:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global instances
drive_auth = DriveAuth(credentials_path="credentials.json", token_path="token.json")
file_cache = FileMetadataCache()
sync_manager = None  # Will be initialized after authentication

def get_optimizer(interactive=False):
    try:
        service = drive_auth.authenticate(interactive=interactive)
        return DriveOptimizer(service, cache=file_cache)
    except Exception as e:
        logger.error(f"Authentication failed: {str(e)}")
        raise HTTPException(status_code=401, detail=f"Authentication failed: {str(e)}")

def init_background_sync():
    """Initialize and start background sync if authenticated."""
    global sync_manager

    if sync_manager and sync_manager._sync_thread and sync_manager._sync_thread.is_alive():
        logger.info("Background sync already running")
        return

    if not os.path.exists("token.json"):
        logger.info("Not authenticated yet, skipping background sync")
        return

    try:
        service = drive_auth.authenticate(interactive=False)
        sync_manager = CacheSyncManager(service, file_cache, sync_interval=600)
        sync_manager.start_background_sync()
        logger.info("Background cache sync started")
    except Exception as e:
        logger.error(f"Failed to start background sync: {e}")

@app.on_event("startup")
async def startup_event():
    """Initialize background sync on app startup."""
    logger.info("App starting up...")
    init_background_sync()

@app.get("/")
def read_root():
    logger.info("Root endpoint called")
    return {"message": "Google Drive Optimizer API is running"}

@app.get("/api/auth/status")
def auth_status():
    logger.info("Checking auth status")
    # Check if token.json exists and is valid
    authenticated = os.path.exists("token.json")
    user_info = {}
    if authenticated:
        try:
            opt = get_optimizer(interactive=False)
            user_info = opt.get_user_info()
            logger.info(f"User authenticated: {user_info.get('user', {}).get('displayName', 'Unknown')}")
        except Exception as e:
            logger.warning(f"Auth check failed despite token existence: {e}")
            authenticated = False
    else:
        logger.info("User not authenticated")
    return {"authenticated": authenticated, "user": user_info}

@app.post("/api/auth/connect")
def connect_drive():
    """Trigger the local auth flow and start background sync."""
    logger.info("Initiating Drive connection")
    try:
        # This will open the browser on the server (local machine)
        service = drive_auth.authenticate(interactive=True)
        logger.info("Drive connection successful")

        # Start background sync after successful authentication
        init_background_sync()

        return {"status": "success", "message": "Authenticated"}
    except Exception as e:
        logger.error(f"Drive connection failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/files/large")
def list_large_files(limit_mb: int = 10):
    logger.info(f"Listing large files (limit: {limit_mb}MB)")
    opt = get_optimizer()
    return opt.list_large_files(limit_mb)

@app.get("/api/files/duplicates")
def list_duplicates(page: int = 1, page_size: int = 50):
    logger.info(f"Listing duplicates (page={page}, page_size={page_size})")
    opt = get_optimizer()
    return opt.find_duplicates(page=page, page_size=page_size)

@app.get("/api/files/old")
def list_old_files(months: int = 6):
    logger.info(f"Listing old files not viewed in {months} months")
    opt = get_optimizer()
    return opt.list_old_files(months)

@app.post("/api/files/trash")
def move_to_trash(file_ids: list[str]):
    logger.info(f"Moving {len(file_ids)} files to trash")
    opt = get_optimizer()
    return opt.move_to_trash(file_ids)

@app.post("/api/files/delete")
def delete_files(file_ids: list[str]):
    logger.warning(f"Permanently deleting {len(file_ids)} files")
    opt = get_optimizer()
    return opt.delete_files(file_ids)

@app.post("/api/trash/empty")
def empty_trash():
    logger.info("Emptying trash")
    opt = get_optimizer()
    return opt.empty_trash()

@app.get("/api/cache/status")
def cache_status():
    """Get cache and sync status."""
    logger.info("Getting cache status")

    cache_stats = file_cache.get_cache_stats()
    sync_status = sync_manager.get_sync_status() if sync_manager else {
        'sync_in_progress': False,
        'last_sync_time': None,
        'last_sync_age_minutes': None,
        'sync_interval_minutes': 10,
        'background_sync_active': False,
        'total_files_in_drive': 0
    }

    return {
        'cache': cache_stats,
        'sync': sync_status
    }

@app.post("/api/cache/sync")
def trigger_sync():
    """Manually trigger cache sync."""
    logger.info("Manual cache sync triggered")

    if not sync_manager:
        init_background_sync()
        return {"status": "sync_started", "message": "Background sync initialized"}

    sync_manager.trigger_sync_now()
    return {"status": "sync_triggered", "message": "Cache sync started in background"}
