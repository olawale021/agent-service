from typing import Any, Dict, Optional
import logging

from supabase import create_client, Client

logger = logging.getLogger(__name__)


class UserPreferencesStore:
    """Long-term user preferences storage using Supabase."""

    TABLE_NAME = "agent_user_preferences"

    def __init__(self, supabase_url: str, supabase_key: str):
        self._url = supabase_url
        self._key = supabase_key
        self._client: Optional[Client] = None

    def _get_client(self) -> Client:
        """Get or create Supabase client."""
        if self._client is None:
            self._client = create_client(self._url, self._key)
        return self._client

    async def get_preferences(self, user_id: str, domain_id: str) -> Dict[str, Any]:
        """
        Get user preferences for a specific domain.

        Args:
            user_id: The user's ID
            domain_id: The domain ID (cvprep or stepmode)

        Returns:
            Dict of preferences, empty dict if not found
        """
        try:
            client = self._get_client()
            result = (
                client.table(self.TABLE_NAME)
                .select("preferences")
                .eq("user_id", user_id)
                .eq("domain_id", domain_id)
                .maybe_single()
                .execute()
            )

            if result.data:
                return result.data.get("preferences", {})
            return {}

        except Exception as e:
            error_str = str(e)
            # Reduce log noise for expected scenarios (table doesn't exist, no data)
            if "404" in error_str or "204" in error_str or "does not exist" in error_str.lower():
                logger.debug(f"No preferences found for user {user_id} (table may not exist): {e}")
            else:
                logger.warning(f"Failed to get preferences for user {user_id}: {e}")
            return {}

    async def save_preferences(
        self,
        user_id: str,
        domain_id: str,
        preferences: Dict[str, Any],
    ) -> bool:
        """
        Save or update user preferences for a specific domain.

        Args:
            user_id: The user's ID
            domain_id: The domain ID (cvprep or stepmode)
            preferences: Dict of preferences to save

        Returns:
            True if successful, False otherwise
        """
        try:
            client = self._get_client()
            client.table(self.TABLE_NAME).upsert(
                {
                    "user_id": user_id,
                    "domain_id": domain_id,
                    "preferences": preferences,
                },
                on_conflict="user_id,domain_id",
            ).execute()
            return True

        except Exception as e:
            logger.error(f"Failed to save preferences for user {user_id}: {e}")
            return False

    async def update_preference(
        self,
        user_id: str,
        domain_id: str,
        key: str,
        value: Any,
    ) -> bool:
        """
        Update a single preference key.

        Args:
            user_id: The user's ID
            domain_id: The domain ID
            key: The preference key to update
            value: The new value

        Returns:
            True if successful, False otherwise
        """
        current = await self.get_preferences(user_id, domain_id)
        current[key] = value
        return await self.save_preferences(user_id, domain_id, current)

    async def delete_preferences(self, user_id: str, domain_id: str) -> bool:
        """
        Delete user preferences for a specific domain.

        Args:
            user_id: The user's ID
            domain_id: The domain ID

        Returns:
            True if successful, False otherwise
        """
        try:
            client = self._get_client()
            client.table(self.TABLE_NAME).delete().eq("user_id", user_id).eq(
                "domain_id", domain_id
            ).execute()
            return True

        except Exception as e:
            logger.error(f"Failed to delete preferences for user {user_id}: {e}")
            return False


def create_preferences_store(supabase_url: str, supabase_key: str) -> UserPreferencesStore:
    """Factory function to create a UserPreferencesStore."""
    return UserPreferencesStore(supabase_url, supabase_key)
