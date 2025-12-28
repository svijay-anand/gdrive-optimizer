import sqlite3
import time
import logging
import threading
from pathlib import Path
from typing import Optional, List, Dict
from contextlib import contextmanager

logger = logging.getLogger(__name__)


def snake_to_camel(snake_str: str) -> str:
    """Convert snake_case to camelCase."""
    components = snake_str.split('_')
    return components[0] + ''.join(x.title() for x in components[1:])


def convert_row_to_api_format(row_dict: Dict) -> Dict:
    """Convert database row (snake_case) to API format (camelCase)."""
    camel_dict = {}
    for key, value in row_dict.items():
        camel_key = snake_to_camel(key)
        # Convert boolean integers back to booleans
        if key in ('trashed', 'has_thumbnail'):
            value = bool(value)
        camel_dict[camel_key] = value
    return camel_dict


class FileMetadataCache:
    """
    SQLite-based cache for storing Google Drive file metadata.
    Thread-safe with automatic concurrency control.
    """

    def __init__(self, db_path="/tmp/gdrive-optimizer-cache/metadata.db"):
        """
        Initialize the SQLite metadata cache.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        # Initialize database and create schema
        self._init_db()
        logger.info(f"SQLite cache initialized: {db_path}")

    def _init_db(self):
        """Create database schema if it doesn't exist."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Create main table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS file_metadata (
                    id TEXT PRIMARY KEY,
                    name TEXT,
                    size INTEGER,
                    mime_type TEXT,
                    modified_time TEXT,
                    viewed_by_me_time TEXT,
                    created_time TEXT,
                    md5_checksum TEXT,
                    trashed INTEGER DEFAULT 0,
                    web_view_link TEXT,
                    thumbnail_link TEXT,
                    has_thumbnail INTEGER DEFAULT 0,
                    cached_at REAL NOT NULL
                )
            """)

            # Create indexes for fast queries
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_size
                ON file_metadata(size)
                WHERE trashed = 0
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_md5_checksum
                ON file_metadata(md5_checksum)
                WHERE md5_checksum IS NOT NULL AND trashed = 0
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_modified_time
                ON file_metadata(modified_time)
                WHERE trashed = 0
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_viewed_by_me_time
                ON file_metadata(viewed_by_me_time)
                WHERE trashed = 0
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_trashed
                ON file_metadata(trashed)
            """)

            # Create sync metadata table for storing sync state
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sync_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at REAL NOT NULL
                )
            """)

            conn.commit()
            logger.info("Database schema initialized")

    @contextmanager
    def _get_connection(self):
        """
        Get a database connection with WAL mode enabled.
        WAL mode allows concurrent reads and writes.
        """
        conn = sqlite3.connect(
            self.db_path,
            check_same_thread=False,
            timeout=10.0
        )
        conn.row_factory = sqlite3.Row

        # Enable WAL mode for better concurrency
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")

        try:
            yield conn
        finally:
            conn.close()

    def store_file(self, file_metadata: Dict):
        """
        Store or update metadata for a single file.
        Thread-safe with INSERT OR REPLACE.

        Args:
            file_metadata: Dict containing file metadata from Google Drive API
        """
        file_id = file_metadata.get('id')
        if not file_id:
            logger.warning("Cannot cache file without ID")
            return

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO file_metadata (
                    id, name, size, mime_type, modified_time,
                    viewed_by_me_time, created_time, md5_checksum,
                    trashed, web_view_link, thumbnail_link,
                    has_thumbnail, cached_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                file_id,
                file_metadata.get('name'),
                int(file_metadata.get('size', 0)) if file_metadata.get('size') else None,
                file_metadata.get('mimeType'),
                file_metadata.get('modifiedTime'),
                file_metadata.get('viewedByMeTime'),
                file_metadata.get('createdTime'),
                file_metadata.get('md5Checksum'),
                1 if file_metadata.get('trashed') else 0,
                file_metadata.get('webViewLink'),
                file_metadata.get('thumbnailLink'),
                1 if file_metadata.get('hasThumbnail') else 0,
                time.time()
            ))
            conn.commit()

    def store_files_batch(self, files: List[Dict]):
        """
        Store metadata for multiple files efficiently using a transaction.

        Args:
            files: List of file metadata dicts
        """
        if not files:
            return

        with self._get_connection() as conn:
            cursor = conn.cursor()

            records = []
            for file_metadata in files:
                file_id = file_metadata.get('id')
                if not file_id:
                    continue

                records.append((
                    file_id,
                    file_metadata.get('name'),
                    int(file_metadata.get('size', 0)) if file_metadata.get('size') else None,
                    file_metadata.get('mimeType'),
                    file_metadata.get('modifiedTime'),
                    file_metadata.get('viewedByMeTime'),
                    file_metadata.get('createdTime'),
                    file_metadata.get('md5Checksum'),
                    1 if file_metadata.get('trashed') else 0,
                    file_metadata.get('webViewLink'),
                    file_metadata.get('thumbnailLink'),
                    1 if file_metadata.get('hasThumbnail') else 0,
                    time.time()
                ))

            cursor.executemany("""
                INSERT OR REPLACE INTO file_metadata (
                    id, name, size, mime_type, modified_time,
                    viewed_by_me_time, created_time, md5_checksum,
                    trashed, web_view_link, thumbnail_link,
                    has_thumbnail, cached_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, records)

            conn.commit()
            logger.info(f"Cached {len(records)} files in batch")

    def get_file(self, file_id: str) -> Optional[Dict]:
        """
        Retrieve metadata for a specific file.

        Args:
            file_id: Google Drive file ID

        Returns:
            File metadata dict or None if not cached
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM file_metadata WHERE id = ?",
                (file_id,)
            )
            row = cursor.fetchone()

            if row:
                return dict(row)
            return None

    def get_large_files(self, limit_bytes: int, max_results: int = 1000) -> List[Dict]:
        """
        Get files larger than the specified size.

        Args:
            limit_bytes: Minimum file size in bytes
            max_results: Maximum number of results

        Returns:
            List of file metadata dicts, sorted by size descending
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM file_metadata
                WHERE size > ? AND trashed = 0
                  AND mime_type != 'application/vnd.google-apps.folder'
                ORDER BY size DESC
                LIMIT ?
            """, (limit_bytes, max_results))

            return [convert_row_to_api_format(dict(row)) for row in cursor.fetchall()]

    def get_duplicates(self) -> List[Dict]:
        """
        Find files with duplicate md5 checksums.

        Returns:
            List of dicts with checksum, count, and file list
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Find checksums that appear more than once
            cursor.execute("""
                SELECT md5_checksum, COUNT(*) as count
                FROM file_metadata
                WHERE md5_checksum IS NOT NULL
                  AND trashed = 0
                  AND mime_type != 'application/vnd.google-apps.folder'
                GROUP BY md5_checksum
                HAVING count > 1
                ORDER BY count DESC
            """)

            duplicate_groups = []
            for row in cursor.fetchall():
                checksum = row['md5_checksum']

                # Get all non-trashed files with this checksum
                cursor.execute("""
                    SELECT * FROM file_metadata
                    WHERE md5_checksum = ? AND trashed = 0
                """, (checksum,))

                files = [convert_row_to_api_format(dict(file_row)) for file_row in cursor.fetchall()]

                # Only include groups that still have 2+ non-trashed files
                if len(files) > 1:
                    duplicate_groups.append({
                        'checksum': checksum,
                        'count': len(files),  # Use actual non-trashed count
                        'files': files
                    })

            return duplicate_groups

    def get_old_files(self, date_threshold: str) -> List[Dict]:
        """
        Get files not viewed since the threshold date (or never viewed).

        Args:
            date_threshold: ISO format date string (e.g., "2024-01-01T00:00:00Z")

        Returns:
            List of file metadata dicts, sorted by size descending
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM file_metadata
                WHERE (viewed_by_me_time < ? OR viewed_by_me_time IS NULL)
                  AND trashed = 0
                  AND mime_type != 'application/vnd.google-apps.folder'
                ORDER BY size DESC
            """, (date_threshold,))

            return [convert_row_to_api_format(dict(row)) for row in cursor.fetchall()]

    def mark_as_trashed(self, file_ids: List[str]):
        """
        Mark files as trashed in the cache.

        Args:
            file_ids: List of file IDs to mark as trashed
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.executemany(
                "UPDATE file_metadata SET trashed = 1 WHERE id = ?",
                [(fid,) for fid in file_ids]
            )
            conn.commit()
            logger.info(f"Marked {len(file_ids)} files as trashed in cache")

    def delete_file(self, file_id: str):
        """
        Remove a file from the cache.

        Args:
            file_id: Google Drive file ID
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM file_metadata WHERE id = ?", (file_id,))
            conn.commit()

    def clear_all(self):
        """Remove all cached file metadata."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM file_metadata")
            conn.commit()
            logger.info("Cleared all cached files")

    def get_cache_stats(self) -> Dict:
        """
        Get statistics about the cache.

        Returns:
            Dict with cache statistics
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Total files
            cursor.execute("SELECT COUNT(*) as count FROM file_metadata WHERE trashed = 0")
            total_files = cursor.fetchone()['count']

            # Cache age
            cursor.execute("""
                SELECT
                    MIN(cached_at) as oldest,
                    MAX(cached_at) as newest
                FROM file_metadata
            """)
            age_row = cursor.fetchone()

            current_time = time.time()
            oldest_age = (current_time - age_row['oldest']) / 60 if age_row['oldest'] else 0
            newest_age = (current_time - age_row['newest']) / 60 if age_row['newest'] else 0

            # Database file size
            db_size = self.db_path.stat().st_size / (1024 * 1024) if self.db_path.exists() else 0

            return {
                'total_files': total_files,
                'cache_size_mb': db_size,
                'oldest_cache_age_minutes': oldest_age,
                'newest_cache_age_minutes': newest_age
            }

    def set_sync_metadata(self, key: str, value: str):
        """
        Store sync metadata (key-value pair).

        Args:
            key: Metadata key
            value: Metadata value (stored as string)
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO sync_metadata (key, value, updated_at)
                VALUES (?, ?, ?)
            """, (key, value, time.time()))
            conn.commit()
            logger.debug(f"Sync metadata stored: {key} = {value}")

    def get_sync_metadata(self, key: str, default=None):
        """
        Retrieve sync metadata by key.

        Args:
            key: Metadata key
            default: Default value if key not found

        Returns:
            Metadata value or default
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT value FROM sync_metadata WHERE key = ?",
                (key,)
            )
            row = cursor.fetchone()
            return row['value'] if row else default


class CacheSyncManager:
    """
    Manages background synchronization of Google Drive files to SQLite cache.
    """

    def __init__(self, drive_service, cache: FileMetadataCache, sync_interval=600, full_sync_interval=86400):
        """
        Initialize the sync manager.

        Args:
            drive_service: Google Drive API service instance
            cache: FileMetadataCache instance
            sync_interval: Seconds between incremental syncs (default: 600 = 10 minutes)
            full_sync_interval: Seconds between full syncs (default: 86400 = 24 hours)
        """
        self.drive_service = drive_service
        self.cache = cache
        self.sync_interval = sync_interval
        self.full_sync_interval = full_sync_interval
        self._sync_thread = None
        self._stop_flag = threading.Event()
        self._last_sync_time = None
        self._last_full_sync_time = None
        self._sync_in_progress = False
        self._incremental_syncs_count = 0

        # Load persisted file count from database
        persisted_count = self.cache.get_sync_metadata('total_files_in_drive', '0')
        self._total_files_in_drive = int(persisted_count)

        logger.info(f"CacheSyncManager initialized (incremental: {sync_interval}s, full: {full_sync_interval}s)")
        if self._total_files_in_drive > 0:
            logger.info(f"Loaded persisted Drive file count: {self._total_files_in_drive}")

    def _full_sync(self):
        """Perform a full sync of all files from Google Drive."""
        logger.info("Starting FULL cache sync from Google Drive")
        self._sync_in_progress = True

        try:
            query = "trashed = false"
            page_token = None
            total_synced = 0

            while True:
                try:
                    response = self.drive_service.files().list(
                        q=query,
                        spaces='drive',
                        fields='nextPageToken, files(id, name, size, mimeType, modifiedTime, '
                               'viewedByMeTime, createdTime, webViewLink, thumbnailLink, '
                               'hasThumbnail, md5Checksum, trashed)',
                        pageSize=1000,
                        pageToken=page_token
                    ).execute()

                    files = response.get('files', [])
                    if files:
                        self.cache.store_files_batch(files)
                        total_synced += len(files)
                        logger.info(f"Full sync: {total_synced} files so far...")

                    page_token = response.get('nextPageToken')
                    if not page_token:
                        break

                except Exception as e:
                    logger.error(f"Error during full sync: {e}")
                    break

            self._last_sync_time = time.time()
            self._last_full_sync_time = time.time()
            self._total_files_in_drive = total_synced

            # Persist file count to database so it survives restarts
            self.cache.set_sync_metadata('total_files_in_drive', str(total_synced))

            logger.info(f"Full sync completed: {total_synced} files synced")

        finally:
            self._sync_in_progress = False

    def _incremental_sync(self):
        """Perform an incremental sync of only modified files since last sync."""
        if not self._last_sync_time:
            logger.info("No previous sync time, performing full sync instead")
            return self._full_sync()

        logger.info("Starting INCREMENTAL cache sync from Google Drive")
        self._sync_in_progress = True

        try:
            # Convert last sync time to ISO format for Google Drive API
            import datetime
            last_sync_dt = datetime.datetime.fromtimestamp(self._last_sync_time, tz=datetime.timezone.utc)
            last_sync_iso = last_sync_dt.isoformat().replace('+00:00', 'Z')

            # Query only files modified since last sync
            query = f"trashed = false and modifiedTime > '{last_sync_iso}'"
            page_token = None
            total_synced = 0

            while True:
                try:
                    response = self.drive_service.files().list(
                        q=query,
                        spaces='drive',
                        fields='nextPageToken, files(id, name, size, mimeType, modifiedTime, '
                               'viewedByMeTime, createdTime, webViewLink, thumbnailLink, '
                               'hasThumbnail, md5Checksum, trashed)',
                        pageSize=1000,
                        pageToken=page_token
                    ).execute()

                    files = response.get('files', [])
                    if files:
                        self.cache.store_files_batch(files)
                        total_synced += len(files)

                    page_token = response.get('nextPageToken')
                    if not page_token:
                        break

                except Exception as e:
                    logger.error(f"Error during incremental sync: {e}")
                    break

            self._last_sync_time = time.time()
            self._incremental_syncs_count += 1

            if total_synced > 0:
                logger.info(f"Incremental sync completed: {total_synced} files updated")
            else:
                logger.info("Incremental sync completed: No files modified since last sync")

        finally:
            self._sync_in_progress = False

    def _sync(self):
        """
        Perform sync - decides between full sync and incremental sync.
        - First sync: Always full
        - Every 24 hours: Full sync
        - Otherwise: Incremental sync
        """
        current_time = time.time()

        # Determine if we need a full sync
        need_full_sync = (
            self._last_full_sync_time is None or  # First sync
            (current_time - self._last_full_sync_time) >= self.full_sync_interval  # Time for periodic full sync
        )

        if need_full_sync:
            self._full_sync()
        else:
            self._incremental_sync()

    def _background_sync_loop(self):
        """Background thread loop for periodic syncing."""
        logger.info("Background sync thread started")

        # Do initial sync immediately (will be full sync)
        self._sync()

        while not self._stop_flag.is_set():
            # Wait for sync interval or until stopped
            if self._stop_flag.wait(timeout=self.sync_interval):
                break

            self._sync()

        logger.info("Background sync thread stopped")

    def start_background_sync(self):
        """Start the background sync thread."""
        if self._sync_thread and self._sync_thread.is_alive():
            logger.warning("Background sync already running")
            return

        self._stop_flag.clear()
        self._sync_thread = threading.Thread(
            target=self._background_sync_loop,
            daemon=True,
            name="CacheSyncThread"
        )
        self._sync_thread.start()
        logger.info("Background sync thread started")

    def stop_background_sync(self):
        """Stop the background sync thread."""
        if not self._sync_thread or not self._sync_thread.is_alive():
            logger.warning("Background sync not running")
            return

        logger.info("Stopping background sync thread...")
        self._stop_flag.set()
        self._sync_thread.join(timeout=5)
        logger.info("Background sync thread stopped")

    def trigger_sync_now(self, force_full=False):
        """
        Manually trigger an immediate sync (non-blocking).

        Args:
            force_full: If True, force a full sync instead of incremental
        """
        if self._sync_in_progress:
            logger.warning("Sync already in progress")
            return

        if force_full:
            sync_thread = threading.Thread(target=self._full_sync, daemon=True)
            logger.info("Manual FULL sync triggered")
        else:
            sync_thread = threading.Thread(target=self._sync, daemon=True)
            logger.info("Manual sync triggered")

        sync_thread.start()

    def get_sync_status(self) -> Dict:
        """
        Get current sync status.

        Returns:
            Dict with sync status information
        """
        current_time = time.time()

        return {
            'sync_in_progress': self._sync_in_progress,
            'last_sync_time': self._last_sync_time,
            'last_sync_age_minutes': (current_time - self._last_sync_time) / 60 if self._last_sync_time else None,
            'last_full_sync_time': self._last_full_sync_time,
            'last_full_sync_age_minutes': (current_time - self._last_full_sync_time) / 60 if self._last_full_sync_time else None,
            'sync_interval_minutes': self.sync_interval / 60,
            'full_sync_interval_hours': self.full_sync_interval / 3600,
            'incremental_syncs_count': self._incremental_syncs_count,
            'total_files_in_drive': self._total_files_in_drive,
            'background_sync_active': self._sync_thread and self._sync_thread.is_alive()
        }
