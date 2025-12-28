from googleapiclient.discovery import build
import datetime
import logging
from .cache import FileMetadataCache

logger = logging.getLogger(__name__)

class DriveOptimizer:
    def __init__(self, service, cache: FileMetadataCache = None):
        self.service = service
        # Use provided cache or create a new one
        self.cache = cache if cache else FileMetadataCache()

    def list_files(self, query, page_size=1000, order_by=None):
        """Generic file lister with pagination."""
        logger.info(f"Listing files with query: {query}")
        files = []
        page_token = None
        while True:
            kwargs = {
                'q': query,
                'spaces': 'drive',
                'fields': 'nextPageToken, files(id, name, size, mimeType, modifiedTime, webViewLink, thumbnailLink, hasThumbnail, md5Checksum, trashed)',
                'pageSize': page_size,
                'pageToken': page_token
            }
            if order_by:
                kwargs['orderBy'] = order_by

            try:
                response = self.service.files().list(**kwargs).execute()
            except Exception as e:
                logger.error(f"Error listing files: {e}")
                raise

            files.extend(response.get('files', []))
            page_token = response.get('nextPageToken', None)
            if not page_token:
                break
        logger.info(f"Found {len(files)} files matching query")
        return files

    def list_large_files(self, limit_mb=10, max_results=1000):
        """
        List files larger than limit_mb, sorted by size descending.
        Uses local cache for fast results.
        """
        logger.info(f"Finding files larger than {limit_mb}MB from cache")
        limit_bytes = limit_mb * 1024 * 1024

        # Query cache instead of Google Drive API
        large_files = self.cache.get_large_files(limit_bytes, max_results)

        logger.info(f"Found {len(large_files)} large files from cache")
        return large_files

    def find_duplicates(self, page=1, page_size=50):
        """
        Find duplicate files based on md5Checksum with pagination.
        Uses local cache for fast results.
        """
        logger.info(f"Finding duplicates from cache (page {page}, size {page_size})")

        # Query cache for duplicates
        all_duplicates = self.cache.get_duplicates()
        all_duplicates.sort(key=lambda group: group.get("count", 0), reverse=True)

        # Paginate results
        total = len(all_duplicates)
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        paginated = all_duplicates[start_idx:end_idx]

        logger.info(f"Found {total} sets of duplicate files from cache, returning page {page}")

        return {
            "duplicates": paginated,
            "page": page,
            "page_size": page_size,
            "total": total,
            "has_more": end_idx < total
        }

    def list_old_files(self, months=6):
        """
        List files not viewed in the last `months` months, sorted by size.
        Uses local cache for fast results.
        """
        logger.info(f"Finding files not viewed in {months} months from cache")
        days = months * 30  # Approximate months to days
        date_threshold = (datetime.datetime.utcnow() - datetime.timedelta(days=days)).isoformat("T") + "Z"

        # Query cache for old files (not viewed)
        old_files = self.cache.get_old_files(date_threshold)

        logger.info(f"Found {len(old_files)} old files from cache")
        return old_files

    def get_user_info(self):
        """Get storage quota info."""
        return self.service.about().get(fields="user, storageQuota").execute()

    def move_to_trash(self, file_ids):
        """Move list of files to trash and update cache."""
        logger.info(f"Moving {len(file_ids)} files to trash")
        results = []
        successfully_trashed = []

        for file_id in file_ids:
            try:
                self.service.files().update(fileId=file_id, body={'trashed': True}).execute()
                results.append({"id": file_id, "status": "trashed"})
                successfully_trashed.append(file_id)
            except Exception as e:
                logger.error(f"Failed to move file {file_id} to trash: {e}")
                results.append({"id": file_id, "status": "error", "error": str(e)})

        # Update cache for successfully trashed files
        if successfully_trashed:
            self.cache.mark_as_trashed(successfully_trashed)

        return results

    def delete_files(self, file_ids):
        """Permanently delete files from Google Drive and cache."""
        logger.warning(f"Permanently deleting {len(file_ids)} files")
        results = []
        successfully_deleted = []

        for file_id in file_ids:
            try:
                self.service.files().delete(fileId=file_id).execute()
                results.append({"id": file_id, "status": "deleted"})
                successfully_deleted.append(file_id)
            except Exception as e:
                logger.error(f"Failed to delete file {file_id}: {e}")
                results.append({"id": file_id, "status": "error", "error": str(e)})

        # Remove from cache for successfully deleted files
        if successfully_deleted:
            for file_id in successfully_deleted:
                self.cache.delete_file(file_id)
            logger.info(f"Removed {len(successfully_deleted)} files from cache")

        return results

    def empty_trash(self):
        """Empty the trash."""
        logger.warning("Emptying trash")
        try:
            self.service.files().emptyTrash().execute()
            logger.info("Trash emptied successfully")
            return {"status": "success"}
        except Exception as e:
            logger.error(f"Failed to empty trash: {e}")
            raise
